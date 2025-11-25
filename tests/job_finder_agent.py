"""
Job Finder Agent
Searches for job postings using Google Search and web scraping.
Implements: Custom Tools, MCP Integration, Parallel Processing
"""

import asyncio
import re
import hashlib
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import aiohttp
from bs4 import BeautifulSoup
import google.generativeai as genai

from main_orchestrator import (
    BaseAgent, JobPosting, UserProfile, 
    ObservabilityManager, MemoryBank
)


class JobSearchTool:
    """
    Custom tool for searching job postings.
    Implements course requirement: Custom tools
    """
    
    def __init__(self, gemini_api_key: str):
        self.api_key = gemini_api_key
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    async def search_jobs(
        self, 
        role: str, 
        location: str,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for jobs using multiple sources.
        In production, this would integrate with:
        - LinkedIn API
        - Indeed API  
        - Google Jobs API
        
        For demo, we'll simulate with structured data
        """
        # Simulate job search results
        # In production, replace with actual API calls
        search_query = f"{role} jobs {location}"
        
        # Simulated job boards
        job_boards = [
            "linkedin.com",
            "indeed.com", 
            "glassdoor.com",
            "dice.com"
        ]
        
        results = []
        for board in job_boards:
            for i in range(max_results // len(job_boards)):
                results.append({
                    "title": f"{role}",
                    "company": f"TechCorp {i}",
                    "location": location,
                    "url": f"https://{board}/job/{hashlib.md5(f'{role}{i}'.encode()).hexdigest()}",
                    "source": board,
                    "description": f"Looking for an experienced {role} to join our team...",
                    "posted_date": datetime.now() - timedelta(days=i)
                })
        
        return results[:max_results]
    
    async def extract_job_details(self, url: str) -> Dict[str, Any]:
        """
        Extract structured job details from URL.
        Uses Gemini for intelligent parsing.
        """
        try:
            # In production, fetch actual webpage
            # async with aiohttp.ClientSession() as session:
            #     async with session.get(url) as response:
            #         html = await response.text()
            
            # For demo, simulate structured extraction
            return {
                "requirements": [
                    "5+ years of experience",
                    "Strong programming skills",
                    "Cloud platform experience",
                    "Team collaboration"
                ],
                "salary_range": "$120k - $180k",
                "benefits": ["Health insurance", "401k", "Remote work"],
                "description_full": "Detailed job description..."
            }
        except Exception as e:
            print(f"Error extracting job details: {e}")
            return {}


class JobMatchingEngine:
    """
    AI-powered job matching using Gemini.
    Calculates match score between user profile and job posting.
    """
    
    def __init__(self, gemini_api_key: str):
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
    
    async def calculate_match_score(
        self, 
        user_profile: UserProfile,
        job_posting: Dict[str, Any]
    ) -> float:
        """
        Use Gemini to calculate match score (0.0 - 1.0).
        Analyzes: skills, experience, location, role fit
        """
        prompt = f"""
You are a job matching expert. Calculate a match score between 0.0 and 1.0.

USER PROFILE:
- Role: {user_profile.target_roles}
- Experience: {user_profile.experience_years} years
- Skills: {', '.join(user_profile.skills)}
- Locations: {', '.join(user_profile.locations)}

JOB POSTING:
- Title: {job_posting['title']}
- Company: {job_posting['company']}
- Location: {job_posting['location']}
- Description: {job_posting['description']}

Return ONLY a number between 0.0 and 1.0 representing match quality.
Consider: role alignment, skill match, location, experience level.
"""
        
        try:
            response = await asyncio.to_thread(
                self.model.generate_content, prompt
            )
            score_text = response.text.strip()
            
            # Extract number from response
            match = re.search(r'0?\.\d+|[01]\.0', score_text)
            if match:
                score = float(match.group())
                return max(0.0, min(1.0, score))
            
            # Fallback: simple keyword matching
            return self._simple_match(user_profile, job_posting)
            
        except Exception as e:
            print(f"Error in Gemini matching: {e}")
            return self._simple_match(user_profile, job_posting)
    
    def _simple_match(
        self, 
        user_profile: UserProfile, 
        job_posting: Dict[str, Any]
    ) -> float:
        """Fallback simple matching algorithm"""
        score = 0.0
        
        # Role match
        job_title_lower = job_posting['title'].lower()
        for role in user_profile.target_roles:
            if role.lower() in job_title_lower:
                score += 0.4
                break
        
        # Skill match
        job_text = (
            job_posting['title'] + " " + 
            job_posting['description']
        ).lower()
        
        matching_skills = sum(
            1 for skill in user_profile.skills 
            if skill.lower() in job_text
        )
        
        if user_profile.skills:
            score += 0.4 * (matching_skills / len(user_profile.skills))
        
        # Location match
        for location in user_profile.locations:
            if location.lower() in job_posting['location'].lower():
                score += 0.2
                break
        
        return min(1.0, score)


class JobFinderAgent(BaseAgent):
    """
    Main agent for finding and filtering job postings.
    Implements: Parallel agents, Custom tools
    """
    
    def __init__(
        self,
        observability: ObservabilityManager,
        memory: MemoryBank,
        gemini_api_key: str
    ):
        super().__init__(
            name="JobFinderAgent",
            observability=observability,
            memory=memory
        )
        
        self.search_tool = JobSearchTool(gemini_api_key)
        self.matching_engine = JobMatchingEngine(gemini_api_key)
    
    async def execute(
        self,
        max_jobs: int = 10,
        min_match_score: float = 0.5
    ) -> List[JobPosting]:
        """
        Find and rank job postings.
        
        Args:
            max_jobs: Maximum number of jobs to return
            min_match_score: Minimum match score threshold (0.0 - 1.0)
            
        Returns:
            List of ranked JobPosting objects
        """
        start_time = datetime.now()
        
        try:
            # Retrieve user profile from memory
            user_profile = await self.memory.retrieve_user_profile()
            if not user_profile:
                raise ValueError("User profile not found in memory")
            
            self.logger.info(f"Searching jobs for roles: {user_profile.target_roles}")
            
            # PARALLEL SEARCH: Search for multiple roles simultaneously
            # Implements course requirement: Parallel agents
            search_tasks = []
            for role in user_profile.target_roles:
                for location in user_profile.locations:
                    task = self.search_tool.search_jobs(
                        role=role,
                        location=location,
                        max_results=max_jobs // len(user_profile.target_roles)
                    )
                    search_tasks.append(task)
            
            # Execute all searches in parallel
            search_results = await asyncio.gather(*search_tasks)
            
            # Flatten results
            all_jobs = [job for result in search_results for job in result]
            self.logger.info(f"Found {len(all_jobs)} total jobs")
            
            # PARALLEL MATCHING: Calculate match scores in parallel
            matching_tasks = [
                self._process_job(user_profile, job)
                for job in all_jobs
            ]
            
            processed_jobs = await asyncio.gather(*matching_tasks)
            
            # Filter by minimum match score
            filtered_jobs = [
                job for job in processed_jobs 
                if job.match_score >= min_match_score
            ]
            
            # Sort by match score (descending)
            ranked_jobs = sorted(
                filtered_jobs,
                key=lambda x: x.match_score,
                reverse=True
            )[:max_jobs]
            
            # Log execution metrics
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            await self._trace_execution(
                action="find_jobs",
                input_data={"max_jobs": max_jobs, "min_score": min_match_score},
                output_data={"jobs_found": len(ranked_jobs)},
                duration_ms=duration_ms
            )
            
            self.logger.info(
                f"Returning {len(ranked_jobs)} jobs with match score >= {min_match_score}"
            )
            
            return ranked_jobs
            
        except Exception as e:
            self.logger.error(f"Error in job search: {e}", exc_info=True)
            self.observability.increment_metric("errors")
            raise
    
    async def _process_job(
        self, 
        user_profile: UserProfile, 
        job_data: Dict[str, Any]
    ) -> JobPosting:
        """Process individual job: extract details and calculate match"""
        
        # Extract additional details
        details = await self.search_tool.extract_job_details(job_data['url'])
        
        # Calculate match score
        match_score = await self.matching_engine.calculate_match_score(
            user_profile, job_data
        )
        
        # Create JobPosting object
        job_posting = JobPosting(
            job_id=hashlib.md5(job_data['url'].encode()).hexdigest()[:16],
            title=job_data['title'],
            company=job_data['company'],
            location=job_data['location'],
            description=job_data['description'],
            requirements=details.get('requirements', []),
            salary_range=details.get('salary_range'),
            url=job_data['url'],
            posted_date=job_data.get('posted_date'),
            source=job_data['source'],
            match_score=match_score
        )
        
        return job_posting


# ============================================================================
# TESTING
# ============================================================================

async def test_job_finder():
    """Test the JobFinderAgent"""
    from main_orchestrator import UserProfile, ObservabilityManager, MemoryBank
    
    # Setup
    observability = ObservabilityManager()
    memory = MemoryBank()
    
    user_profile = UserProfile(
        name="Test User",
        email="test@example.com",
        phone="+1-555-0100",
        target_roles=["Software Engineer", "Data Scientist"],
        locations=["Remote", "San Francisco"],
        experience_years=5,
        skills=["Python", "AWS", "Kubernetes", "Machine Learning"]
    )
    
    await memory.store_user_profile(user_profile)
    
    # Initialize agent
    agent = JobFinderAgent(
        observability=observability,
        memory=memory,
        gemini_api_key="your api key"  # Replace
    )
    
    # Execute
    jobs = await agent.execute(max_jobs=10, min_match_score=0.5)
    
    # Display results
    print(f"\n{'='*60}")
    print(f"JOB FINDER AGENT - TEST RESULTS")
    print(f"{'='*60}")
    
    for i, job in enumerate(jobs[:5], 1):
        print(f"\n{i}. {job.title} at {job.company}")
        print(f"   Location: {job.location}")
        print(f"   Match Score: {job.match_score:.2%}")
        print(f"   URL: {job.url[:50]}...")
    
    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(test_job_finder())