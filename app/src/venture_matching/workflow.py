"""
Main workflow orchestrator for venture-mentor matching.
"""

import os
import logging
import openai
import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple, Optional, List
import json # Added missing import

from .config import Config
from .data_loader import load_venture_profiles, load_mentor_data, prepare_venture_text, prepare_mentor_text
from .embeddings import generate_embeddings_batch, save_embeddings, load_embeddings, compute_all_similarities
from .matching import generate_match_report, process_top_matches_for_alignment

logger = logging.getLogger(__name__)

class VentureMentorMatcher:
    """Main class for venture-mentor matching workflow."""
    
    def __init__(self, config: Config, openai_client: openai.OpenAI):
        """
        Initialize the matcher.
        
        Args:
            config: Configuration object
            openai_client: OpenAI client instance
        """
        self.config = config
        self.client = openai_client
        
        # Set up logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    def run_full_workflow(self, job_id=None) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame], Optional[str]]:
        """
        Run the complete venture-mentor matching workflow.
        
        Returns:
            Tuple of (semantic_match_df, alignment_df, dashboard_path)
        """
        try:
            logger.info("🚀 Starting Venture-Mentor Matching Workflow...")
            
            # Step 1: Load Data
            logger.info("🔍 Step 1: Loading data...")
            venture_profiles = self._load_venture_data()
            if not venture_profiles:
                logger.critical("❌ No valid venture profiles loaded. Aborting workflow.")
                return None, None, None
            
            mentors_df = self._load_mentor_data()
            if mentors_df.empty:
                logger.critical("❌ No valid mentor data loaded. Aborting workflow.")
                return None, None, None
            
            # Step 2: Generate/Load Embeddings
            logger.info("\n🧠 Step 2: Managing embeddings...")
            venture_embeddings, mentor_embeddings = self._manage_embeddings(venture_profiles, mentors_df)
            
            if not venture_embeddings or not mentor_embeddings:
                logger.critical("❌ Failed to generate embeddings. Aborting workflow.")
                return None, None, None
            
            # Step 3: Compute Similarities
            logger.info("\n📊 Step 3: Computing semantic similarities...")
            similarities = compute_all_similarities(venture_embeddings, mentor_embeddings)
            
            # Step 4: Generate Semantic Match Report
            logger.info("\n📋 Step 4: Generating semantic match report...")
            ventures_map = {vp['id']: vp for vp in venture_profiles}
            semantic_report_prefix = os.path.join(self.config.results_dir, 'match_report_semantic')
            semantic_match_df = generate_match_report(similarities, ventures_map, semantic_report_prefix, mentors_df)
            
            if semantic_match_df.empty:
                logger.warning("Semantic match report is empty. Further processing might be limited.")
                return semantic_match_df, pd.DataFrame(), None
            
            # Step 5: AI Alignment Scoring
            logger.info("\n⚖️ Step 5: Performing AI-driven alignment scoring...")
            alignment_df = self._perform_alignment_scoring(semantic_match_df, ventures_map, mentors_df, job_id=job_id)

            # --- NEW: Save merged alignment + mentor info CSV ---
            if alignment_df is not None and not alignment_df.empty:
                merged_df = alignment_df.merge(mentors_df, how='left', left_on='mentor_id', right_on='mentor_id', suffixes=('', '_mentor'))
                merged_csv_path = os.path.join(self.config.results_dir, 'alignment_results', 'alignment_results_with_mentor_info.csv')
                merged_df.to_csv(merged_csv_path, index=False, encoding='utf-8')
                logger.info(f"Saved merged alignment + mentor info CSV to: {merged_csv_path}")

            # Step 6: Generate Dashboard (placeholder)
            logger.info("\n📈 Step 6: Generating dashboard...")
            dashboard_path = self._generate_dashboard(alignment_df)

            # --- NEW: Generate comprehensive HTML report ---
            self._generate_comprehensive_report(alignment_df, semantic_match_df, mentors_df)

            logger.info("\n🎉 Workflow successfully completed!")
            return semantic_match_df, alignment_df, dashboard_path
            
        except Exception as e:
            logger.critical(f"❌ Critical error in workflow: {e}", exc_info=True)
            return None, None, None
    
    def _load_venture_data(self) -> List[Dict[str, Any]]:
        """Load venture profile data."""
        return load_venture_profiles(self.config.profiles_dir)
    
    def _load_mentor_data(self) -> pd.DataFrame:
        """Load mentor data."""
        return load_mentor_data(self.config.mentors_file)
    
    def _manage_embeddings(self, venture_profiles: List[Dict[str, Any]], mentors_df: pd.DataFrame) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray]]:
        """Generate or load embeddings for ventures and mentors."""
        venture_emb_path = os.path.join(self.config.embeddings_dir, 'venture_embeddings.json')
        mentor_emb_path = os.path.join(self.config.embeddings_dir, 'mentor_embeddings.json')
        
        # Load existing embeddings
        loaded_venture_embs = load_embeddings(venture_emb_path)
        loaded_mentor_embs = load_embeddings(mentor_emb_path)
        
        # Generate missing venture embeddings
        ventures_to_embed = [vp for vp in venture_profiles 
                           if vp['id'] not in loaded_venture_embs or 
                           not isinstance(loaded_venture_embs.get(vp['id']), np.ndarray) or 
                           loaded_venture_embs.get(vp['id']).size == 0]
        
        if ventures_to_embed:
            logger.info(f"Generating embeddings for {len(ventures_to_embed)} ventures.")
            venture_texts = [prepare_venture_text(vp) for vp in ventures_to_embed]
            new_v_embs = generate_embeddings_batch(
                venture_texts, self.config.batch_size, self.config.embedding_model, self.client
            )
            
            for vp, emb in zip(ventures_to_embed, new_v_embs):
                if emb:
                    loaded_venture_embs[vp['id']] = np.array(emb)
            
            save_embeddings(loaded_venture_embs, venture_emb_path)
        
        # Generate missing mentor embeddings
        unique_mentor_ids = mentors_df['mentor_id'].unique()
        mentors_to_embed = [mid for mid in unique_mentor_ids 
                          if mid not in loaded_mentor_embs or 
                          not isinstance(loaded_mentor_embs.get(mid), np.ndarray) or 
                          loaded_mentor_embs.get(mid).size == 0]
        
        if mentors_to_embed:
            logger.info(f"Generating embeddings for {len(mentors_to_embed)} mentors.")
            mentor_texts = [prepare_mentor_text(mentors_df[mentors_df['mentor_id'] == mid].iloc[0]) 
                          for mid in mentors_to_embed]
            new_m_embs = generate_embeddings_batch(
                mentor_texts, self.config.batch_size, self.config.embedding_model, self.client
            )
            
            for mid, emb in zip(mentors_to_embed, new_m_embs):
                if emb:
                    loaded_mentor_embs[mid] = np.array(emb)
            
            save_embeddings(loaded_mentor_embs, mentor_emb_path)
        
        # Filter valid embeddings
        final_v_embs = {k: v for k, v in loaded_venture_embs.items() 
                       if isinstance(v, np.ndarray) and v.size > 0}
        final_m_embs = {k: v for k, v in loaded_mentor_embs.items() 
                       if isinstance(v, np.ndarray) and v.size > 0}
        
        return final_v_embs, final_m_embs
    
    def _perform_alignment_scoring(self, semantic_match_df: pd.DataFrame, ventures_map: Dict[str, Dict[str, Any]], mentors_df: pd.DataFrame, job_id=None) -> pd.DataFrame:
        """Perform AI-driven alignment scoring."""
        align_results_main_dir = os.path.join(self.config.results_dir, 'alignment_results')
        align_results_md_dir = os.path.join(self.config.results_dir, 'alignment_results_markdown')
        os.makedirs(align_results_main_dir, exist_ok=True)
        os.makedirs(align_results_md_dir, exist_ok=True)
        from venture_matching import matching
        return matching.process_top_matches_for_alignment(
            semantic_match_df, ventures_map, mentors_df,
            align_results_main_dir, align_results_md_dir,
            self.config.top_matches_per_venture,
            self.config.alignment_model, self.client,
            job_id=job_id
        )
    
    def _generate_dashboard(self, alignment_df: pd.DataFrame) -> Optional[str]:
        """Generate dashboard (placeholder implementation)."""
        if alignment_df.empty:
            logger.warning("No alignment data available for dashboard generation.")
            return None
        
        # Simple HTML dashboard
        dashboard_path = os.path.join(self.config.results_dir, 'dashboard.html')
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Venture-Mentor Matching Dashboard</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; }}
                .summary {{ background-color: #f0f0f0; padding: 15px; border-radius: 5px; }}
                .downloads {{ background-color: #e8f4fa; padding: 15px; border-radius: 5px; margin-bottom: 20px; }}
                table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #4CAF50; color: white; }}
            </style>
        </head>
        <body>
            <h1>Venture-Mentor Matching Dashboard</h1>
            
            <div class="downloads">
                <h2>Download Reports</h2>
                <ul>
                    <li><a href="match_report_semantic.csv" download>Semantic Match Report (CSV)</a></li>
                    <li><a href="match_report_semantic.xlsx" download>Semantic Match Report (Excel)</a></li>
                    <li><a href="alignment_results/alignment_results.csv" download>Alignment Results (CSV)</a></li>
                    <li><a href="alignment_results/alignment_results.xlsx" download>Alignment Results (Excel)</a></li>
                    <li><a href="alignment_results_markdown/" target="_blank">Individual Venture Reports (Markdown folder)</a></li>
                </ul>
            </div>
            
            <div class="summary">
                <h2>Summary Statistics</h2>
                <p><strong>Total Matches:</strong> {len(alignment_df)}</p>
                <p><strong>Unique Ventures:</strong> {alignment_df['venture_id'].nunique()}</p>
                <p><strong>Unique Mentors:</strong> {alignment_df['mentor_id'].nunique()}</p>
                <p><strong>VIM Matches:</strong> {alignment_df.get('vim_status', pd.Series([False])).sum()}</p>
            </div>
            
            <h2>Top Matches</h2>
            <table>
                <tr>
                    <th>Venture</th>
                    <th>Mentor</th>
                    <th>Company</th>
                    <th>Overall Fit</th>
                    <th>Recommendation</th>
                    <th>VIM</th>
                </tr>
        """
        
        # Add top matches to table
        for _, row in alignment_df.head(20).iterrows():
            overall_fit = row.get('overall_fit', {})
            if isinstance(overall_fit, dict):
                fit_score = overall_fit.get('score', 'N/A')
            else:
                fit_score = 'N/A'
            
            vim_status = "✓" if row.get('vim_status', False) else ""
            
            html_content += f"""
                <tr>
                    <td>{row.get('venture_name', 'N/A')}</td>
                    <td>{row.get('mentor_name', 'N/A')}</td>
                    <td>{row.get('mentor_company', 'N/A')}</td>
                    <td>{fit_score}</td>
                    <td>{row.get('recommendation', 'N/A')}</td>
                    <td>{vim_status}</td>
                </tr>
            """
        
        html_content += """
            </table>
        </body>
        </html>
        """
        
        with open(dashboard_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"Dashboard generated: {dashboard_path}")
        return dashboard_path

    def _generate_comprehensive_report(self, alignment_df: pd.DataFrame, semantic_match_df: pd.DataFrame, mentors_df: pd.DataFrame) -> Optional[str]:
        """Generate a streamlined HTML report: Venture Profile (pretty), top 10 matches table, detailed match descriptions."""
        if alignment_df.empty:
            logger.warning("No alignment data available for comprehensive report generation.")
            return None

        report_path = os.path.join(self.config.results_dir, 'full_report.html')

        # Get the venture name (assume single venture for this report)
        venture_name = alignment_df['venture_name'].iloc[0] if 'venture_name' in alignment_df else 'Venture'
        # Try to load the full o3 profile JSON for the venture from the results directory
        full_profile = None
        results_dir = self.config.results_dir
        venture_id = None
        logger.info("[DEBUG] Starting venture profile loading logic")
        if 'venture_id' in alignment_df:
            venture_id = alignment_df['venture_id'].iloc[0]
            profile_json_path = os.path.join(results_dir, f'{venture_id}_o3_enhanced_profile.json')
            logger.info(f"[DEBUG] Attempting to load o3 profile for venture_id={venture_id} from {profile_json_path}")
            if os.path.exists(profile_json_path):
                try:
                    with open(profile_json_path, 'r', encoding='utf-8') as pf:
                        full_profile = json.load(pf)
                    logger.info(f"[DEBUG] Loaded o3 profile for venture_id={venture_id}")
                except Exception as e:
                    logger.warning(f"[DEBUG] Could not load o3 profile JSON for venture_id={venture_id}: {e}")
            else:
                logger.warning(f"[DEBUG] o3 profile JSON not found for venture_id={venture_id} at {profile_json_path}")
        # Fallback: use previous logic
        if full_profile is not None:
            venture_profile = full_profile
            logger.info("[DEBUG] Using loaded o3 profile for venture_profile")
        else:
            logger.info("[DEBUG] Using fallback venture_profile from alignment_df")
            venture_profile = alignment_df.iloc[0].to_dict()
        logger.info(f"[DEBUG] venture_profile keys: {list(venture_profile.keys())}")

        # Helper for pretty rendering
        def render_field(label, value):
            if value is None or value == '' or value == {} or value == []:
                return f"<p><strong>{label}:</strong> N/A</p>"
            if isinstance(value, dict):
                items = "".join([f"<li><strong>{k}:</strong> {render_field('', v).replace('<p><strong>:</strong> ','').replace('</p>','')}</li>" for k, v in value.items()])
                return f"<p><strong>{label}:</strong></p><ul>{items}</ul>"
            if isinstance(value, list):
                if all(isinstance(x, dict) for x in value):
                    # Table for list of dicts
                    keys = sorted({k for d in value for k in d.keys()})
                    rows = "".join(["<tr>" + "".join([f"<td>{d.get(k,'')}</td>" for k in keys]) + "</tr>" for d in value])
                    header = "".join([f"<th>{k}</th>" for k in keys])
                    return f"<p><strong>{label}:</strong></p><table><tr>{header}</tr>{rows}</table>"
                else:
                    items = "".join([f"<li>{str(x)}</li>" for x in value])
                    return f"<p><strong>{label}:</strong></p><ul>{items}</ul>"
            return f"<p><strong>{label}:</strong> {value}</p>"

        # Rank by overall_fit score (descending)
        def get_fit_score(row):
            overall_fit = row.get('overall_fit', {})
            try:
                return float(overall_fit.get('score', 0)) if isinstance(overall_fit, dict) else 0
            except Exception:
                return 0
        alignment_df = alignment_df.copy()
        alignment_df['__fit_score'] = alignment_df.apply(get_fit_score, axis=1)
        ranked_matches = alignment_df.sort_values(by='__fit_score', ascending=False).head(10)

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>{venture_name} - Venture-Mentor Matching Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 20px; background: #f8f9fa; }}
                h1, h2, h3 {{ color: #2c3e50; }}
                .section {{ background: #fff; border-radius: 8px; box-shadow: 0 2px 8px #0001; margin-bottom: 24px; padding: 20px; }}
                table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #4CAF50; color: white; }}
                .match-detail {{ margin-bottom: 32px; padding: 16px; border-left: 4px solid #4CAF50; background: #f4f8f4; }}
                .profile-section {{ background: #f4f8fa; padding: 20px; border-radius: 8px; }}
                details {{ margin-bottom: 24px; }}
                summary {{ font-size: 1.3em; font-weight: bold; cursor: pointer; }}
            </style>
        </head>
        <body>
            <h1>{venture_name} - Venture-Mentor Matching Report</h1>
            <details class='section profile-section'>
                <summary>Venture Profile</summary>
"""
        # Render all main profile fields in schema order
        html += render_field("One Line Pitch", venture_profile.get('one_line_pitch'))
        html += render_field("Problem Statement", venture_profile.get('problem_statement'))
        html += render_field("Solution Overview", venture_profile.get('solution_overview'))
        html += render_field("Technology Summary", venture_profile.get('technology_summary'))
        html += render_field("Market Opportunity", venture_profile.get('market_opportunity'))
        html += render_field("Team Composition", venture_profile.get('team_composition'))
        html += render_field("Mentorship Needs", venture_profile.get('mentorship_needs'))
        html += render_field("Support Requirements", venture_profile.get('support_requirements'))
        html += render_field("University Connection", venture_profile.get('university_connection'))
        html += "</details>"
        # Top matches table
        html += """
            <div class='section'>
                <h2>Top 10 Matches (Ranked by Overall Fit)</h2>
                <table>
                    <tr>
                        <th>Mentor</th>
                        <th>Company</th>
                        <th>Overall Fit</th>
                        <th>Recommendation</th>
                        <th>Email</th>
                        <th>LinkedIn</th>
                    </tr>"""
        for _, row in ranked_matches.iterrows():
            overall_fit = row.get('overall_fit', {})
            fit_score = overall_fit.get('score', 'N/A') if isinstance(overall_fit, dict) else 'N/A'
            mentor_id = row.get('mentor_id', '')
            mentor_info = mentors_df[mentors_df['mentor_id'] == mentor_id].iloc[0].to_dict() if mentor_id in mentors_df['mentor_id'].values else {}
            email = mentor_info.get('Email', 'N/A')
            email_link = f"<a href='mailto:{email}'>{email}</a>" if email and email != 'N/A' else 'N/A'
            linkedin = mentor_info.get('LinkedIn URL', 'N/A')
            linkedin_link = f"<a href='{linkedin}' target='_blank'>{linkedin}</a>" if linkedin and linkedin != 'N/A' else 'N/A'
            html += f"""
                    <tr>
                        <td>{row.get('mentor_name', 'N/A')}</td>
                        <td>{row.get('mentor_company', 'N/A')}</td>
                        <td>{fit_score}</td>
                        <td>{row.get('recommendation', 'N/A')}</td>
                        <td>{email_link}</td>
                        <td>{linkedin_link}</td>
                    </tr>"""
        html += """
                </table>
            </div>
        """
        # Detailed match descriptions
        html += "<div class='section'><h2>Detailed Match Descriptions</h2>"
        for idx, row in ranked_matches.iterrows():
            mentor_id = row.get('mentor_id', '')
            mentor_info = mentors_df[mentors_df['mentor_id'] == mentor_id].iloc[0].to_dict() if mentor_id in mentors_df['mentor_id'].values else {}
            overall_fit = row.get('overall_fit', {})
            fit_score = overall_fit.get('score', 'N/A') if isinstance(overall_fit, dict) else 'N/A'
            email = mentor_info.get('Email', 'N/A')
            email_link = f"<a href='mailto:{email}'>{email}</a>" if email and email != 'N/A' else 'N/A'
            linkedin = mentor_info.get('LinkedIn URL', 'N/A')
            linkedin_link = f"<a href='{linkedin}' target='_blank'>{linkedin}</a>" if linkedin and linkedin != 'N/A' else 'N/A'
            html += f"""
            <div class='match-detail'>
                <h3>{idx+1}. {row.get('mentor_name', 'N/A')} ({row.get('mentor_company', 'N/A')})</h3>
                <p><strong>Overall Fit:</strong> {fit_score}/10</p>
                <p><strong>Recommendation:</strong> {row.get('recommendation', 'N/A')}</p>
                <p><strong>Email:</strong> {email_link}</p>
                <p><strong>LinkedIn:</strong> {linkedin_link}</p>
                <p><strong>Key Benefits:</strong> {', '.join(row.get('key_benefits', [])) if row.get('key_benefits') else 'N/A'}</p>
                <p><strong>Potential Concerns:</strong> {', '.join(row.get('potential_concerns', [])) if row.get('potential_concerns') else 'N/A'}</p>
                <h4>Mentor Details</h4>
                <ul>
                    <li><strong>Name:</strong> {mentor_info.get('mentor_name', 'N/A')}</li>
                    <li><strong>Company:</strong> {mentor_info.get('mentor_company', 'N/A')}</li>
                    <li><strong>Position:</strong> {mentor_info.get('mentor_position', 'N/A')}</li>
                    <li><strong>Industry:</strong> {mentor_info.get('mentor_industry', 'N/A')}</li>
                    <li><strong>Email:</strong> {email_link}</li>
                    <li><strong>LinkedIn:</strong> {linkedin_link}</li>
                    <li><strong>Expertise Areas:</strong> {mentor_info.get('Expertise Areas', 'N/A')}</li>
                    <li><strong>Years of Experience:</strong> {mentor_info.get('Years of Experience', 'N/A')}</li>
                </ul>
                <h4>All Scores & Explanations</h4>
                <table>
                    <tr><th>Score Name</th><th>Value</th><th>Explanation</th></tr>"""
            # Add all scores and explanations from the row
            for key, value in row.items():
                if key.endswith('_score') or key.endswith('_fit') or key in ['similarity_score', 'normalized_score', 'similarity_rank']:
                    explanation = row.get(f'{key}_explanation', '')
                    html += f"<tr><td>{key}</td><td>{value}</td><td>{explanation}</td></tr>"
            # Add overall_fit explanation if present
            if isinstance(overall_fit, dict) and 'explanation' in overall_fit:
                html += f"<tr><td>overall_fit</td><td>{overall_fit.get('score', 'N/A')}</td><td>{overall_fit.get('explanation', '')}</td></tr>"
            html += """
                </table>
            </div>"""
        html += "</div>"
        html += "</body></html>"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(html)
        logger.info(f"Comprehensive report generated: {report_path}")
        return report_path

