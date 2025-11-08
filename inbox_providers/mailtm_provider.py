"""
Mail.tm provider implementation for creating temporary email inboxes.
"""
import asyncio
import json
import logging
import random
import string
from datetime import datetime
from typing import Optional, Dict, Any, List

import aiohttp

from . import (
    InboxProvider,
    EmailMessage,
    InboxCreationError,
    MessageRetrievalError,
    InboxProviderError,
)

logger = logging.getLogger(__name__)

# Mail.tm API endpoints
BASE_URL = "https://api.mail.tm"
CREATE_ACCOUNT_URL = f"{BASE_URL}/accounts"
GET_TOKEN_URL = f"{BASE_URL}/token"
MESSAGES_URL = f"{BASE_URL}/messages"

class MailTmProvider(InboxProvider):
    """Mail.tm provider for creating temporary email inboxes."""
    
    def __init__(self, api_url: str = None):
        """Initialize the Mail.tm provider.
        
        Args:
            api_url: Base URL for the Mail.tm API. Defaults to the public API.
        """
        self.api_url = api_url.rstrip('/') if api_url else BASE_URL
        self.session = None
        self.token = None
        self._account = None
    
    async def __aenter__(self):
        await self._ensure_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
    
    async def _ensure_session(self):
        """Ensure we have an active aiohttp session."""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                base_url=self.api_url,
                headers={
                    'Accept': 'application/json',
                    'Content-Type': 'application/json',
                }
            )
    
    async def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make an authenticated request to the Mail.tm API."""
        await self._ensure_session()
        
        url = f"{self.api_url}{endpoint}"
        headers = kwargs.pop('headers', {})
        
        if self.token:
            headers['Authorization'] = f"Bearer {self.token}"
        
        try:
            async with self.session.request(
                method, 
                url, 
                headers=headers, 
                **kwargs
            ) as response:
                response.raise_for_status()
                if response.status == 204:  # No content
                    return {}
                return await response.json()
        except aiohttp.ClientError as e:
            logger.error(f"API request failed: {e}")
            raise InboxProviderError(f"API request failed: {e}")
    
    def _generate_random_username(self, length: int = 10) -> str:
        """Generate a random username for the email address."""
        chars = string.ascii_lowercase + string.digits
        return ''.join(random.choice(chars) for _ in range(length))
    
    async def create_inbox(self) -> dict:
        """Create a new inbox and return its details."""
        try:
            # Generate random credentials
            username = self._generate_random_username()
            password = self._generate_random_username(16)
            
            # Create account
            account_data = {
                "address": f"{username}@mail.tm",
                "password": password
            }
            
            # First create the account
            account = await self._request(
                'POST', 
                '/accounts',
                json=account_data
            )
            
            # Then get the authentication token
            token_data = await self._request(
                'POST',
                '/token',
                json={
                    "address": account_data["address"],
                    "password": account_data["password"]
                }
            )
            
            self.token = token_data.get('token')
            self._account = {
                'id': account.get('id'),
                'address': account.get('address'),
                'password': password,
                'token': self.token
            }
            
            return self._account
            
        except Exception as e:
            logger.error(f"Failed to create inbox: {e}")
            raise InboxCreationError(f"Failed to create inbox: {e}")
    
    async def get_messages(self, inbox_id: str = None) -> List[EmailMessage]:
        """Retrieve all messages for the current inbox."""
        if not self.token and not inbox_id:
            raise MessageRetrievalError("No active session or inbox ID provided")
        
        try:
            response = await self._request('GET', '/messages')
            messages = response.get('hydra:member', [])
            
            result = []
            for msg in messages:
                # Get full message details
                msg_details = await self._request('GET', f"/messages/{msg['id']}")
                result.append(EmailMessage(
                    message_id=msg['id'],
                    subject=msg_details.get('subject', ''),
                    sender=msg_details.get('from', {}).get('address', ''),
                    recipient=msg_details.get('to', [{}])[0].get('address', ''),
                    body=msg_details.get('text', ''),
                    html=msg_details.get('html', []),
                    received_at=datetime.fromisoformat(
                        msg_details.get('createdAt', '').replace('Z', '+00:00')
                    )
                ))
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to retrieve messages: {e}")
            raise MessageRetrievalError(f"Failed to retrieve messages: {e}")
    
    async def get_latest_message(self, inbox_id: str = None) -> Optional[EmailMessage]:
        """Get the most recent message from the inbox."""
        messages = await self.get_messages(inbox_id)
        return messages[0] if messages else None
    
    async def wait_for_message(
        self, 
        inbox_id: str = None, 
        timeout: int = 60, 
        poll_interval: int = 5
    ) -> Optional[EmailMessage]:
        """Wait for a message to arrive in the inbox.
        
        Args:
            inbox_id: The inbox ID to check for messages
            timeout: Maximum time to wait in seconds
            poll_interval: Time between checks in seconds
            
        Returns:
            The first message that arrives, or None if timeout is reached
        """
        start_time = asyncio.get_event_loop().time()
        
        while (asyncio.get_event_loop().time() - start_time) < timeout:
            messages = await self.get_messages(inbox_id)
            if messages:
                return messages[0]
                
            await asyncio.sleep(poll_interval)
        
        return None
    
    async def close(self):
        """Close the HTTP session."""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
        self.token = None
        self._account = None


async def create_mailtm_provider(api_url: str = None) -> MailTmProvider:
    """Create and initialize a MailTmProvider instance."""
    provider = MailTmProvider(api_url)
    await provider._ensure_session()
    return provider
