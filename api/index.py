"""
Vercel Serverless Function Entry Point for Venture-Mentor Matching

This file exports the Flask app for Vercel's serverless Python runtime.
"""

from app import app

# Vercel requires the Flask app to be exported as 'app'
# This allows Vercel to handle incoming requests
def handler(request):
    """
    Vercel serverless function handler.

    Args:
        request: The incoming HTTP request

    Returns:
        The Flask app response
    """
    return app(request.environ, lambda *args: None)

# Export the Flask app for Vercel
# Vercel will use this 'app' variable as the WSGI application
__all__ = ['app']
