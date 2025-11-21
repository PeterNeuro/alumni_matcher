"""
Configuration settings for the venture-mentor matching system.
"""

import os
from typing import Dict, Any

class Config:
    """Configuration class for the venture-mentor matching system."""
    
    def __init__(self, data_dir: str = "./data"):
        self.data_dir = data_dir
        self.profiles_dir = os.path.join(data_dir, "profiles")
        self.mentors_file = os.path.join(data_dir, "mentors", "mentors_for_matching.xlsx")
        self.embeddings_dir = os.path.join(data_dir, "embeddings")
        self.results_dir = os.path.join(data_dir, "results")
        
        # API and model settings
        self.batch_size = 20
        self.embedding_model = 'text-embedding-3-small'
        self.alignment_model = 'gpt-3.5-turbo'
        self.top_matches_per_venture = 10
        
        # Create required directories
        self._create_directories()
    
    def _create_directories(self):
        """Create required directories if they don't exist."""
        directories = [
            self.data_dir,
            self.profiles_dir,
            self.embeddings_dir,
            self.results_dir,
            os.path.join(self.results_dir, 'alignment_results_markdown'),
            os.path.join(self.results_dir, 'checkpoints')
        ]
        
        for directory in directories:
            os.makedirs(directory, exist_ok=True)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            'data_dir': self.data_dir,
            'profiles_dir': self.profiles_dir,
            'mentors_file': self.mentors_file,
            'embeddings_dir': self.embeddings_dir,
            'results_dir': self.results_dir,
            'batch_size': self.batch_size,
            'embedding_model': self.embedding_model,
            'alignment_model': self.alignment_model,
            'top_matches_per_venture': self.top_matches_per_venture
        }

# Default configuration
DEFAULT_CONFIG = Config()

