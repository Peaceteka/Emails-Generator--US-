""
Email content parsing utilities for extracting verification links and OTPs.
"""
import re
from typing import Optional, List, Pattern, Dict, Any
from dataclasses import dataclass
from urllib.parse import urlparse, parse_qs
import logging

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

@dataclass
class VerificationInfo:
    """Container for extracted verification information."""
    verification_url: Optional[str] = None
    verification_code: Optional[str] = None
    verification_method: Optional[str] = None  # 'link', 'code', or None
    matched_pattern: Optional[str] = None
    raw_content: Optional[str] = None


class EmailParser:
    ""
    Parser for extracting verification links and codes from email content.
    
    Supports both HTML and plain text emails, with configurable patterns
    for matching verification URLs and codes.
    """
    
    # Common verification URL patterns
    DEFAULT_URL_PATTERNS = [
        r"https?://[^\s'"]+/verify/[^\s'"]+",  # /verify/abc123
        r"https?://[^\s'"]+/confirm/[^\s'"]+",  # /confirm/abc123
        r"https?://[^\s'"]+/activate/[^\s'"&]+",  # /activate/abc123
        r"https?://[^\s'"]+/auth/verify[^\s'"]+",  # /auth/verify?token=abc
        r"https?://[^\s'"]+/account/verify[^\s'"]+",  # /account/verify?token=abc
    ]
    
    # Common verification code patterns (6-8 digits or alphanumeric)
    DEFAULT_CODE_PATTERNS = [
        r"\b\d{6}\b",  # 6-digit code
        r"\b\d{8}\b",  # 8-digit code
        r"\b[A-Z0-9]{6}\b",  # 6-char alphanumeric
        r"\b[A-Z0-9]{8}\b",  # 8-char alphanumeric
    ]
    
    def __init__(
        self,
        url_patterns: Optional[List[str]] = None,
        code_patterns: Optional[List[str]] = None,
        link_text_keywords: Optional[List[str]] = None,
    ):
        """
        Initialize the email parser.
        
        Args:
            url_patterns: List of regex patterns for matching verification URLs
            code_patterns: List of regex patterns for matching verification codes
            link_text_keywords: List of keywords to look for in link text
        """
        self.url_patterns = [re.compile(p, re.IGNORECASE) for p in (url_patterns or self.DEFAULT_URL_PATTERNS)]
        self.code_patterns = [re.compile(p) for p in (code_patterns or self.DEFAULT_CODE_PATTERNS)]
        self.link_text_keywords = link_text_keywords or [
            'verify', 'confirm', 'activate', 'verification', 'confirmation', 'activation'
        ]
    
    def extract_verification_info(self, email_content: str, is_html: bool = True) -> VerificationInfo:
        """
        Extract verification information from email content.
        
        Args:
            email_content: The raw email content (HTML or plain text)
            is_html: Whether the content is HTML (default: True)
            
        Returns:
            VerificationInfo object containing extracted information
        """
        info = VerificationInfo(raw_content=email_content)
        
        if is_html:
            # Parse HTML content
            soup = BeautifulSoup(email_content, 'html.parser')
            
            # First, try to find verification links in anchor tags
            for a in soup.find_all('a', href=True):
                href = a.get('href', '').strip()
                link_text = a.get_text().strip().lower()
                
                # Check if the link text contains verification keywords
                is_verification_link = any(
                    keyword in link_text 
                    for keyword in self.link_text_keywords
                )
                
                # Check if the URL matches any verification pattern
                url_match = self._match_verification_url(href)
                
                if url_match or is_verification_link:
                    info.verification_url = href
                    info.verification_method = 'link'
                    info.matched_pattern = url_match or 'link_text_keyword'
                    break
            
            # If no verification link found, try to find a verification code in the text
            if not info.verification_url:
                text_content = soup.get_text()
                info.verification_code = self._extract_verification_code(text_content)
                if info.verification_code:
                    info.verification_method = 'code'
        else:
            # For plain text emails, just search the entire content
            info.verification_url = self._extract_verification_url(email_content)
            if info.verification_url:
                info.verification_method = 'link'
            else:
                info.verification_code = self._extract_verification_code(email_content)
                if info.verification_code:
                    info.verification_method = 'code'
        
        return info
    
    def _extract_verification_url(self, text: str) -> Optional[str]:
        ""Extract a verification URL from text."""
        for url in re.findall(r'https?://\S+', text):
            if self._match_verification_url(url):
                return url
        return None
    
    def _match_verification_url(self, url: str) -> Optional[str]:
        ""Check if a URL matches any verification pattern."""
        for pattern in self.url_patterns:
            if pattern.search(url):
                return pattern.pattern
        return None
    
    def _extract_verification_code(self, text: str) -> Optional[str]:
        ""Extract a verification code from text."""
        for pattern in self.code_patterns:
            match = pattern.search(text)
            if match:
                return match.group(0)
        return None
    
    @staticmethod
    def extract_query_param(url: str, param_name: str) -> Optional[str]:
        ""Extract a query parameter from a URL."""
        try:
            query = urlparse(url).query
            params = parse_qs(query)
            return params.get(param_name, [None])[0]
        except Exception as e:
            logger.warning(f"Failed to extract query param '{param_name}' from URL: {e}")
            return None


def create_default_parser() -> EmailParser:
    ""Create a parser with default patterns."""
    return EmailParser()
