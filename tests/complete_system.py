"""
Complete Job Hunt Assistant - Integrated System
Production-ready implementation with all agents coordinated.

Architecture:
    JobHuntOrchestrator
         │
         ├── JobFinderAgent (Parallel search across multiple sources)
         ├── ResumeTailorAgent (Sequential: content → PDF generation)
         ├── ApplicationTrackerAgent (State management)
         └── FollowUpAgent (Loop agent for continuous monitoring)
"""

import asyncio
import os
from pathlib import Path
from typing import Optional
from datetime import datetime
import logging

# Import all components
from main_orchestrator import (
    JobHuntOrchestrator, UserProfile, ObservabilityManager,
    MemoryBank, InMemorySessionService
)
from job_finder_agent import JobFinderAgent
from resume_tailor_agent import ResumeTailorAgent
from tracker_followup_agents import (
    ApplicationTrackerAgent, FollowUpAgent,
    EmailTool, SchedulerAgent
)


class JobHuntAssistant:
    """
    Main application class integrating all agents.
    Provides high-level interface for job hunting automation.
    """
    
    def __init__(
        self,
        user_profile: UserProfile,
        gemini_api_key: str,
        email_config: Optional[dict] = None,
        storage_path: Path = Path("./job_hunt_data")
    ):
        """
        Initialize the Job Hunt Assistant.
        
        Args:
            user_profile: User's professional profile
            gemini_api_key: Google Gemini API key
            email_config: Optional SMTP configuration
            storage_path: Path for data storage
        """
        self.user_profile = user_profile
        self.gemini_api_key = gemini_api_key
        self.storage_path = storage_path
        self.storage_path.mkdir(exist_ok=True)
        
        # Core services
        self.observability = ObservabilityManager()
        self.memory = MemoryBank(storage_path=storage_path / "memory")
        self.session_service = InMemorySessionService()
        
        # Email tool
        self.email_tool = EmailTool(
            sender_email=email_config.get("sender_email") if email_config else None,
            sender_password=email_config.get("sender_password") if email_config else None
        )
        
        # Initialize agents
        self._initialize_agents()
        
        self.logger = logging.getLogger(__name__)
        self.logger.info("Job Hunt Assistant initialized")
    
    def _initialize_agents(self):
        """Initialize all agents with dependencies"""
        
        # Job Finder Agent
        self.job_finder = JobFinderAgent(
            observability=self.observability,
            memory=self.memory,
            gemini_api_key=self.gemini_api_key
        )
        
        # Resume Tailor Agent
        self.resume_tailor = ResumeTailorAgent(
            observability=self.observability,
            memory=self.memory,
            gemini_api_key=self.gemini_api_key
        )
        
        # Application Tracker Agent
        self.tracker = ApplicationTrackerAgent(
            observability=self.observability,
            memory=self.memory
        )
        
        # Follow-up Agent
        self.followup = FollowUpAgent(
            observability=self.observability,
            memory=self.memory,
            gemini_api_key=self.gemini_api_key,
            email_tool=self.email_tool
        )
        
        # Scheduler Agent
        self.scheduler = SchedulerAgent(
            observability=self.observability,
            memory=self.memory,
            tracker_agent=self.tracker,
            followup_agent=self.followup
        )
    
    async def setup(self):
        """Setup assistant (store profile, initialize state)"""
        await self.memory.store_user_profile(self.user_profile)
        self.logger.info("Assistant setup complete")
    
    async def find_jobs(
        self,
        max_jobs: int = 20,
        min_match_score: float = 0.6
    ):
        """
        Find relevant job postings.
        
        Args:
            max_jobs: Maximum jobs to return
            min_match_score: Minimum match score (0.0-1.0)
            
        Returns:
            List of JobPosting objects
        """
        self.logger.info(f"Finding jobs (max={max_jobs}, min_score={min_match_score})")
        
        jobs = await self.job_finder.execute(
            max_jobs=max_jobs,
            min_match_score=min_match_score
        )
        
        print(f"\n✓ Found {len(jobs)} matching jobs")
        return jobs
    
    async def prepare_applications(
        self,
        jobs,
        generate_cover_letters: bool = True
    ):
        """
        Generate tailored resumes and cover letters.
        
        Args:
            jobs: List of JobPosting objects
            generate_cover_letters: Whether to generate cover letters
            
        Returns:
            List of ApplicationRecord objects
        """
        self.logger.info(f"Preparing applications for {len(jobs)} jobs")
        
        applications = await self.resume_tailor.execute(
            job_postings=jobs,
            generate_cover_letter=generate_cover_letters
        )
        
        print(f"\n✓ Prepared {len(applications)} application packages")
        return applications
    
    async def track_applications(self, applications):
        """
        Track applications in memory bank.
        
        Args:
            applications: List of ApplicationRecord objects
            
        Returns:
            Statistics dictionary
        """
        self.logger.info(f"Tracking {len(applications)} applications")
        
        stats = await self.tracker.execute(applications)
        
        print(f"\n✓ Tracking {stats['total_applications']} applications")
        return stats
    
    async def send_followups(
        self,
        days_after_application: int = 7
    ):
        """
        Send follow-up emails for pending applications.
        
        Args:
            days_after_application: Days to wait before follow-up
            
        Returns:
            Number of follow-ups sent
        """
        self.logger.info(f"Checking for follow-ups (after {days_after_application} days)")
        
        # Get applications needing follow-up
        apps = await self.tracker.get_applications_needing_followup(
            days_since_applied=days_after_application
        )
        
        if not apps:
            print("\n✓ No follow-ups needed at this time")
            return 0
        
        # Send follow-ups
        count = await self.followup.execute(
            applications=apps,
            days_after_application=days_after_application
        )
        
        print(f"\n✓ Sent {count} follow-up emails")
        return count
    
    async def run_full_pipeline(
        self,
        max_jobs: int = 20,
        min_match_score: float = 0.6,
        generate_cover_letters: bool = True
    ):
        """
        Execute complete job hunt pipeline.
        
        Pipeline:
        1. Find jobs
        2. Prepare applications (resume + cover letter)
        3. Track applications
        4. Setup follow-up monitoring
        
        Args:
            max_jobs: Maximum jobs to process
            min_match_score: Minimum match score threshold
            generate_cover_letters: Whether to generate cover letters
        """
        print(f"\n{'='*70}")
        print(f"  JOB HUNT ASSISTANT - FULL PIPELINE")
        print(f"{'='*70}\n")
        
        try:
            # Step 1: Find jobs
            print("STEP 1: Finding relevant jobs...")
            jobs = await self.find_jobs(
                max_jobs=max_jobs,
                min_match_score=min_match_score
            )
            
            if not jobs:
                print("\n⚠ No matching jobs found. Try adjusting criteria.")
                return
            
            # Step 2: Prepare applications
            print("\nSTEP 2: Preparing application materials...")
            applications = await self.prepare_applications(
                jobs=jobs,
                generate_cover_letters=generate_cover_letters
            )
            
            # Step 3: Track applications
            print("\nSTEP 3: Tracking applications...")
            stats = await self.track_applications(applications)
            
            # Step 4: Display results
            print("\n" + "="*70)
            print("  PIPELINE COMPLETE - SUMMARY")
            print("="*70)
            print(f"  Jobs Found:           {len(jobs)}")
            print(f"  Applications Prepared: {len(applications)}")
            print(f"  Average Match Score:   {stats['avg_match_score']:.1%}")
            print(f"  Storage Location:      {self.storage_path}")
            print("="*70 + "\n")
            
            # Display metrics
            metrics = self.observability.get_metrics()
            print("METRICS:")
            for key, value in metrics.items():
                print(f"  {key}: {value}")
            
            # Export traces
            self.observability.export_traces(
                self.storage_path / "traces.json"
            )
            print(f"\n✓ Observability data exported to {self.storage_path}/traces.json")
            
        except Exception as e:
            self.logger.error(f"Pipeline error: {e}", exc_info=True)
            print(f"\n✗ Pipeline failed: {e}")
            raise
    
    async def start_continuous_monitoring(
        self,
        check_interval_hours: int = 24,
        followup_days: int = 7
    ):
        """
        Start continuous monitoring for follow-ups.
        Implements: Long-running operations
        
        Args:
            check_interval_hours: Hours between checks
            followup_days: Days to wait before follow-up
        """
        print(f"\n{'='*70}")
        print(f"  STARTING CONTINUOUS MONITORING")
        print(f"{'='*70}")
        print(f"  Check Interval: {check_interval_hours} hours")
        print(f"  Follow-up After: {followup_days} days")
        print(f"  Press Ctrl+C to stop")
        print(f"{'='*70}\n")
        
        try:
            await self.scheduler.execute(
                check_interval_hours=check_interval_hours,
                followup_days=followup_days
            )
        except KeyboardInterrupt:
            print("\n\nStopping monitoring...")
            self.scheduler.stop()
            print("✓ Monitoring stopped\n")
    
    def get_application_status(self, app_id: str = None):
        """
        Get status of applications.
        
        Args:
            app_id: Optional specific application ID
        """
        # This would query the memory bank
        # Implementation for status retrieval
        pass


# ============================================================================
# CLI INTERFACE
# ============================================================================

async def interactive_cli():
    """Interactive CLI for the Job Hunt Assistant"""
    
    print(f"\n{'='*70}")
    print(f"  AI JOB HUNT ASSISTANT")
    print(f"  5-Day AI Agents Intensive Course - Capstone Project")
    print(f"{'='*70}\n")
    
    # Get user input
    print("Let's set up your profile...\n")
    
    name = input("Your Name: ") or "John Doe"
    email = input("Your Email: ") or "john.doe@example.com"
    phone = input("Your Phone: ") or "+1-555-0100"
    
    print("\nTarget Roles (comma-separated):")
    roles_input = input("Roles: ") or "Software Engineer,Data Scientist,DevOps Engineer"
    target_roles = [r.strip() for r in roles_input.split(",")]
    
    print("\nPreferred Locations (comma-separated):")
    locations_input = input("Locations: ") or "Remote,San Francisco"
    locations = [l.strip() for l in locations_input.split(",")]
    
    experience_years = int(input("\nYears of Experience: ") or "5")
    
    print("\nSkills (comma-separated):")
    skills_input = input("Skills: ") or "Python,AWS,Docker,Kubernetes"
    skills = [s.strip() for s in skills_input.split(",")]
    
    # Get API key
    print("\n" + "="*70)
    gemini_key = input("Google Gemini API Key: ") or os.getenv("GEMINI_API_KEY")
    
    if not gemini_key:
        print("\n⚠ No API key provided. Using demo mode (limited functionality)")
        gemini_key = "demo_key"
    
    # Create user profile
    user_profile = UserProfile(
        name=name,
        email=email,
        phone=phone,
        target_roles=target_roles,
        locations=locations,
        experience_years=experience_years,
        skills=skills,
        education=[
            {
                "degree": "Bachelor's Degree",
                "institution": "University",
                "year": "2018"
            }
        ],
        work_experience=[
            {
                "title": target_roles[0] if target_roles else "Software Engineer",
                "company": "Tech Company",
                "duration": f"{experience_years} years",
                "responsibilities": [
                    "Led development projects",
                    "Collaborated with cross-functional teams",
                    "Implemented best practices"
                ]
            }
        ]
    )
    
    # Initialize assistant
    assistant = JobHuntAssistant(
        user_profile=user_profile,
        gemini_api_key=gemini_key
    )
    
    await assistant.setup()
    
    # Menu
    while True:
        print(f"\n{'='*70}")
        print("MAIN MENU")
        print("="*70)
        print("1. Run Full Pipeline (Find jobs → Prepare applications → Track)")
        print("2. Find Jobs Only")
        print("3. Send Follow-ups")
        print("4. View Statistics")
        print("5. Start Continuous Monitoring")
        print("6. Exit")
        print("="*70)
        
        choice = input("\nSelect option (1-6): ")
        
        if choice == "1":
            max_jobs = int(input("Max jobs to process (default 20): ") or "20")
            min_score = float(input("Minimum match score 0-1 (default 0.6): ") or "0.6")
            await assistant.run_full_pipeline(
                max_jobs=max_jobs,
                min_match_score=min_score,
                generate_cover_letters=True
            )
        
        elif choice == "2":
            max_jobs = int(input("Max jobs to find (default 20): ") or "20")
            jobs = await assistant.find_jobs(max_jobs=max_jobs)
            print("\nTop Matches:")
            for i, job in enumerate(jobs[:5], 1):
                print(f"{i}. {job.title} at {job.company} - Score: {job.match_score:.1%}")
        
        elif choice == "3":
            days = int(input("Follow up after how many days? (default 7): ") or "7")
            await assistant.send_followups(days_after_application=days)
        
        elif choice == "4":
            stats = await assistant.tracker._generate_statistics()
            print("\nAPPLICATION STATISTICS:")
            print(f"  Total: {stats['total_applications']}")
            for status, count in stats['by_status'].items():
                print(f"  {status}: {count}")
        
        elif choice == "5":
            await assistant.start_continuous_monitoring()
        
        elif choice == "6":
            print("\n✓ Thank you for using Job Hunt Assistant!\n")
            break


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Main entry point with default demo run"""
    
    # Check for environment variable for non-interactive mode
    if os.getenv("JOB_HUNT_INTERACTIVE", "true").lower() == "true":
        await interactive_cli()
    else:
        # Quick demo run
        user_profile = UserProfile(
            name="Demo User",
            email="demo@example.com",
            phone="+1-555-0100",
            target_roles=["Software Engineer", "Data Scientist"],
            locations=["Remote", "San Francisco"],
            experience_years=5,
            skills=["Python", "AWS", "Docker", "Machine Learning"]
        )
        
        assistant = JobHuntAssistant(
            user_profile=user_profile,
            gemini_api_key=os.getenv("GEMINI_API_KEY", "demo_key")
        )
        
        await assistant.setup()
        await assistant.run_full_pipeline(
            max_jobs=10,
            min_match_score=0.5,
            generate_cover_letters=True
        )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n✓ Program terminated by user\n")
    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n✗ Fatal error: {e}\n")