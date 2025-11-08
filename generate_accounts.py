#!/usr/bin/env python3
"""
Generate realistic U.S. user identities for testing.
"""
import json
import random
import string
import argparse
from pathlib import Path
from faker import Faker
from typing import List, Dict, Any


class AccountGenerator:
    """Generate realistic U.S. user accounts with emails and passwords."""
    
    def __init__(self, locale: str = "en_US"):
        """Initialize the account generator with the specified locale."""
        self.fake = Faker(locale)
    
    def generate_password(self, length: int = 12) -> str:
        """Generate a random password with letters, digits, and special characters."""
        chars = string.ascii_letters + string.digits + "!@#$%^&*"
        return ''.join(random.choice(chars) for _ in range(length))
    
    def generate_username(self, first_name: str, last_name: str) -> str:
        """Generate a username from first and last name."""
        patterns = [
            f"{first_name.lower()}.{last_name.lower()}",
            f"{first_name.lower()}{last_name.lower()}",
            f"{first_name[0].lower()}{last_name.lower()}",
            f"{first_name.lower()}{random.randint(100, 999)}",
        ]
        return random.choice(patterns)
    
    def generate_account(self) -> Dict[str, str]:
        """Generate a single user account."""
        first_name = self.fake.first_name()
        last_name = self.fake.last_name()
        username = self.generate_username(first_name, last_name)
        
        return {
            "first_name": first_name,
            "last_name": last_name,
            "username": username,
            "email": f"{username}@example.com",  # Will be replaced by the email provider
            "password": self.generate_password(),
        }
    
    def generate_accounts(self, count: int) -> List[Dict[str, str]]:
        """Generate multiple user accounts."""
        return [self.generate_account() for _ in range(count)]


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Generate test user accounts.")
    parser.add_argument(
        "--count",
        type=int,
        default=10,
        help="Number of accounts to generate (default: 10)",
    )
    parser.add_argument(
        "--out",
        type=str,
        default="accounts.json",
        help="Output file path (default: accounts.json)",
    )
    parser.add_argument(
        "--format",
        choices=["json", "csv"],
        default="json",
        help="Output format (default: json)",
    )
    return parser.parse_args()


def save_accounts(accounts: List[Dict[str, str]], output_path: str, format: str = "json") -> None:
    """Save accounts to a file in the specified format."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    if format == "json":
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(accounts, f, indent=2, ensure_ascii=False)
    elif format == "csv":
        import csv
        fieldnames = ["first_name", "last_name", "username", "email", "password"]
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(accounts)


def main():
    """Main entry point."""
    args = parse_arguments()
    generator = AccountGenerator()
    accounts = generator.generate_accounts(args.count)
    save_accounts(accounts, args.out, args.format)
    print(f"Generated {len(accounts)} accounts in {args.out}")


if __name__ == "__main__":
    main()
