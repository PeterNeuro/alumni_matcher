"""
Venture-Mentor Matching System

A comprehensive system for matching startup ventures with suitable alumni mentors
using AI-powered semantic analysis and alignment scoring.
"""

from .config import Config, DEFAULT_CONFIG
from .workflow import VentureMentorMatcher
from .data_loader import load_venture_profiles, load_mentor_data
from .embeddings import generate_embeddings_batch, compute_all_similarities
from .matching import generate_match_report, process_top_matches_for_alignment

__version__ = "1.0.0"
__author__ = "University of Sydney"

__all__ = [
    'Config',
    'DEFAULT_CONFIG',
    'VentureMentorMatcher',
    'load_venture_profiles',
    'load_mentor_data',
    'generate_embeddings_batch',
    'compute_all_similarities',
    'generate_match_report',
    'process_top_matches_for_alignment'
]

