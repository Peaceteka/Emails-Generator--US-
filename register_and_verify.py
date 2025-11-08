#!/usr/bin/env python3
"""
Main script for registering users and verifying their email addresses.
"""
import asyncio
import csv
import json
import logging
import os
import random
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, AsyncGenerator

import aiohttp
import async_timeout
from dotenv import load_dotenv

from inbox_providers import InboxProvider, InboxProviderError, EmailMessage
from inbox_providers.mailtm_provider import MailTmProvider
from utils.logger import configure_logging, get_logger
from utils.parser import EmailParser, VerificationInfo

# Configure logging
logger = get_logger(__name__)

# Load environment variables
load_dotenv()

# Configuration defaults
DEFAULT_CONFIG = {
    "target_reg_url": os.getenv("TARGET_REG_URL", ""),
    "verify_pattern": os.getenv("TARGET_VERIFY_PATTERN", ""),
    "inbox_provider": os.getenv("INBOX_PROVIDER", "mailtm").lower(),
    "concurrency": int(os.getenv("CONCURRENCY", "5")),
    "batch_size": int(os.getenv("BATCH_SIZE", "10")),
    "retry_count": int(os.getenv("RETRY_COUNT", "3")),
    "rate_limit_ms": int(os.getenv("RATE_LIMIT_MS", "1000")),
    "timeout_seconds": int(os.getenv("TIMEOUT_SECONDS", "300")),  # 5 minutes
}


@dataclass
class UserAccount:
    """Represents a user account for registration."""
    first_name: str
    last_name: str
    email: str
    password: str
    username: Optional[str] = None
    registration_data: Dict[str, Any] = field(default_factory=dict)
    registration_status: str = "pending"  # pending, success, failed
    verification_status: str = "pending"  # pending, verified, failed, timeout
    verification_url: Optional[str] = None
    verification_code: Optional[str] = None
    error_message: Optional[str] = None
    inbox_provider: Optional[str] = None
    inbox_id: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the user account to a dictionary."""
        result = asdict(self)
        # Remove sensitive data
        result.pop('password', None)
        result.pop('registration_data', None)
        return result


class AccountVerifier:
    """Handles the process of registering and verifying user accounts."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the account verifier with the given configuration."""
        self.config = config
        self.parser = EmailParser()
        self.session = None
        self.semaphore = asyncio.Semaphore(config["concurrency"])
        self.rate_limit = config["rate_limit_ms"] / 1000  # Convert to seconds
        self.results = []
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()
    
    async def create_inbox_provider(self) -> InboxProvider:
        """Create an instance of the configured inbox provider."""
        provider_name = self.config["inbox_provider"].lower()
        
        if provider_name == "mailtm":
            api_url = os.getenv("MAILTM_API_URL")
            return await MailTmProvider(api_url).__aenter__()
        else:
            raise ValueError(f"Unsupported inbox provider: {provider_name}")
    
    async def register_user(
        self, 
        user: UserAccount, 
        inbox_provider: InboxProvider
    ) -> UserAccount:
        """Register a user with the target application."""
        try:
            # Create an inbox for the user
            inbox = await inbox_provider.create_inbox()
            user.inbox_id = inbox.get("id")
            user.email = inbox.get("address")
            user.inbox_provider = self.config["inbox_provider"]
            
            # Prepare registration data
            registration_data = {
                "email": user.email,
                "password": user.password,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username or f"{user.first_name.lower()}{user.last_name.lower()}",
            }
            
            # Make the registration request
            async with self.session.post(
                self.config["target_reg_url"],
                json=registration_data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status >= 400:
                    error_text = await response.text()
                    user.registration_status = "failed"
                    user.error_message = f"Registration failed with status {response.status}: {error_text}"
                else:
                    user.registration_status = "success"
                    user.registration_data = await response.json()
            
            return user
            
        except Exception as e:
            user.registration_status = "failed"
            user.error_message = f"Registration error: {str(e)}"
            logger.error(f"Error registering user {user.email}: {e}", exc_info=True)
            return user
    
    async def verify_email(
        self, 
        user: UserAccount, 
        inbox_provider: InboxProvider
    ) -> UserAccount:
        """Wait for and process the verification email."""
        if user.registration_status != "success":
            user.verification_status = "failed"
            user.error_message = "Skipping verification: registration failed"
            return user
        
        try:
            # Wait for the verification email
            message = await inbox_provider.wait_for_message(
                inbox_id=user.inbox_id,
                timeout=self.config["timeout_seconds"]
            )
            
            if not message:
                user.verification_status = "timeout"
                user.error_message = "Timed out waiting for verification email"
                return user
            
            # Parse the email content
            is_html = bool(message.html)
            content = message.html if is_html else message.body
            
            info = self.parser.extract_verification_info(content, is_html=is_html)
            
            if info.verification_url:
                user.verification_url = info.verification_url
                user.verification_status = "verified"
                
                # If there's a custom verification pattern, check if it matches
                if self.config["verify_pattern"]:
                    import re
                    if not re.search(self.config["verify_pattern"], info.verification_url):
                        user.verification_status = "failed"
                        user.error_message = "Verification URL does not match the expected pattern"
            
            elif info.verification_code:
                user.verification_code = info.verification_code
                user.verification_status = "verified"
                
                # If there's a custom verification pattern, check if it matches
                if self.config["verify_pattern"]:
                    import re
                    if not re.match(self.config["verify_pattern"], info.verification_code):
                        user.verification_status = "failed"
                        user.error_message = "Verification code does not match the expected pattern"
            
            else:
                user.verification_status = "failed"
                user.error_message = "No verification link or code found in the email"
            
            return user
            
        except Exception as e:
            user.verification_status = "failed"
            user.error_message = f"Verification error: {str(e)}"
            logger.error(f"Error verifying email for {user.email}: {e}", exc_info=True)
            return user
    
    async def process_user(self, user: UserAccount) -> UserAccount:
        """Process a single user account through registration and verification."""
        async with self.semaphore:
            # Rate limiting
            await asyncio.sleep(random.uniform(0, self.rate_limit * 2))
            
            async with await self.create_inbox_provider() as inbox_provider:
                # Register the user
                user = await self.register_user(user, inbox_provider)
                
                # If registration was successful, verify the email
                if user.registration_status == "success":
                    user = await self.verify_email(user, inbox_provider)
                
                # Log the result
                result = user.to_dict()
                self.results.append(result)
                
                # Log progress
                total = len(self.results)
                logger.info(
                    f"Processed {total} users | "
                    f"Registered: {sum(1 for r in self.results if r['registration_status'] == 'success')} | "
                    f"Verified: {sum(1 for r in self.results if r['verification_status'] == 'verified')}"
                )
                
                return user
    
    async def process_users(self, users: List[UserAccount]) -> List[Dict[str, Any]]:
        """Process multiple user accounts with concurrency control."""
        tasks = []
        
        for user in users:
            task = asyncio.create_task(self.process_user(user))
            tasks.append(task)
            
            # Add a small delay between task creation to avoid thundering herd
            await asyncio.sleep(0.1)
        
        # Wait for all tasks to complete
        await asyncio.gather(*tasks, return_exceptions=True)
        
        return [user.to_dict() for user in users]
    
    def save_results(self, output_file: str = "accounts_result.csv") -> None:
        """Save the results to a CSV file."""
        if not self.results:
            logger.warning("No results to save")
            return
        
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Define the CSV fields
        fields = [
            'first_name', 'last_name', 'email', 'username',
            'inbox_provider', 'inbox_id', 'registration_status',
            'verification_status', 'verification_url', 'error_message',
            'created_at'
        ]
        
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            
            for result in self.results:
                # Only include the defined fields
                row = {field: result.get(field, '') for field in fields}
                writer.writerow(row)
        
        logger.info(f"Results saved to {output_path.absolute()}")


async def load_accounts(input_file: str) -> List[UserAccount]:
    """Load user accounts from a JSON or CSV file."""
    input_path = Path(input_file)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")
    
    if input_path.suffix.lower() == '.json':
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            data = [data]
        
        return [UserAccount(**item) for item in data]
    
    elif input_file.lower().endswith('.csv'):
        import csv
        users = []
        
        with open(input_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                users.append(UserAccount(
                    first_name=row.get('first_name', ''),
                    last_name=row.get('last_name', ''),
                    email=row.get('email', ''),
                    username=row.get('username', ''),
                    password=row.get('password', ''),
                ))
        
        return users
    
    else:
        raise ValueError(f"Unsupported file format: {input_path.suffix}")


def parse_arguments():
    """Parse command line arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Register and verify user accounts.")
    
    # Required arguments
    parser.add_argument(
        "--accounts",
        type=str,
        required=True,
        help="Path to the input JSON or CSV file containing user accounts"
    )
    
    # Optional arguments
    parser.add_argument(
        "--output",
        type=str,
        default="accounts_result.csv",
        help="Output CSV file path (default: accounts_result.csv)"
    )
    
    parser.add_argument(
        "--provider",
        type=str,
        default=DEFAULT_CONFIG["inbox_provider"],
        choices=["mailtm", "mailtrap", "mailslurp"],
        help=f"Email inbox provider (default: {DEFAULT_CONFIG['inbox_provider']})"
    )
    
    parser.add_argument(
        "--concurrency",
        type=int,
        default=DEFAULT_CONFIG["concurrency"],
        help=f"Maximum number of concurrent requests (default: {DEFAULT_CONFIG['concurrency']})"
    )
    
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_CONFIG["timeout_seconds"],
        help=f"Timeout in seconds for waiting for verification emails (default: {DEFAULT_CONFIG['timeout_seconds']})"
    )
    
    parser.add_argument(
        "--rate-limit",
        type=float,
        default=DEFAULT_CONFIG["rate_limit_ms"] / 1000,
        help=f"Delay between requests in seconds (default: {DEFAULT_CONFIG['rate_limit_ms']/1000:.2f})"
    )
    
    return parser.parse_args()


async def main():
    """Main entry point."""
    # Parse command line arguments
    args = parse_arguments()
    
    # Configure logging
    configure_logging(
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        log_file=os.getenv("LOG_FILE"),
        json_format=os.getenv("LOG_JSON", "false").lower() == "true"
    )
    
    # Load configuration
    config = DEFAULT_CONFIG.copy()
    config.update({
        "inbox_provider": args.provider,
        "concurrency": args.concurrency,
        "timeout_seconds": args.timeout,
        "rate_limit_ms": args.rate_limit * 1000,  # Convert to milliseconds
    })
    
    logger.info(f"Starting account verification with config: {config}")
    
    try:
        # Load user accounts
        users = await load_accounts(args.accounts)
        logger.info(f"Loaded {len(users)} user accounts from {args.accounts}")
        
        # Process users
        async with AccountVerifier(config) as verifier:
            await verifier.process_users(users)
            
            # Save results
            verifier.save_results(args.output)
            
            # Print summary
            total = len(verifier.results)
            registered = sum(1 for r in verifier.results if r["registration_status"] == "success")
            verified = sum(1 for r in verifier.results if r["verification_status"] == "verified")
            
            logger.info(
                f"Processing complete. "
                f"Total: {total}, Registered: {registered}, Verified: {verified}"
            )
    
    except Exception as e:
        logger.error(f"An error occurred: {str(e)}", exc_info=True)
        raise


if __name__ == "__main__":
    asyncio.run(main())
