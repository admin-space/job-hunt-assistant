"""
AI Job Hunt Assistant - Main Orchestrator
5-Day AI Agents Intensive Course Capstone Project
Track: Concierge Agents

Multi-agent system for automated job searching, resume tailoring, 
application tracking, and follow-up management.
"""

import asyncio
import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field, validator
from dataclasses import dataclass, field


# ============================================================================
# CONFIGURATION & MODELS
# ============================================================================

class JobStatus(str, Enum):
    """Application status tracking"""
    FOUND = "found"
    RESUME_TAILORED = "resume_tailored"
    APPLIED = "applied"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    REJECTED = "rejected"
    OFFER = "offer"


class UserProfile(BaseModel):
    """User profile with validation"""
    name: str
    email: str
    phone: str
    target_roles: List[str] = Field(
        default_factory=lambda: ["Software Engineer", "Data Scientist", "DevOps Engineer", "Cloud Engineer"]
    )
    locations: List[str] = Field(default_factory=lambda: ["Remote", "US"])
    experience_years: int = Field(ge=0, le=50)
    skills: List[str] = Field(default_factory=list)
    education: List[Dict[str, str]] = Field(default_factory=list)
    work_experience: List[Dict[str, Any]] = Field(default_factory=list)
    
    @validator('email')
    def validate_email(cls, v):
        if '@' not in v:
            raise ValueError('Invalid email format')
        return v


class JobPosting(BaseModel):
    """Structured job posting data"""
    job_id: str
    title: str
    company: str
    location: str
    description: str
    requirements: List[str] = Field(default_factory=list)
    salary_range: Optional[str] = None
    url: str
    posted_date: Optional[datetime] = None
    source: str = "web_search"
    match_score: float = Field(ge=0.0, le=1.0, default=0.0)
    

class ApplicationRecord(BaseModel):
    """Application tracking record"""
    id: str
    job_posting: JobPosting
    status: JobStatus = JobStatus.FOUND
    tailored_resume_path: Optional[str] = None
    cover_letter_path: Optional[str] = None
    applied_date: Optional[datetime] = None
    last_follow_up: Optional[datetime] = None
    notes: str = ""
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


# ============================================================================
# MEMORY & SESSION MANAGEMENT
# ============================================================================

class InMemorySessionService:
    """
    Session management for conversation state.
    Implements course requirement: Sessions & state management
    """
    
    def __init__(self):
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(__name__)
    
    async def create_session(self, session_id: str) -> Dict[str, Any]:
        """Create new session"""
        self.sessions[session_id] = {
            "created_at": datetime.now(),
            "context": {},
            "history": []
        }
        self.logger.info(f"Session created: {session_id}")
        return self.sessions[session_id]
    
    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session"""
        return self.sessions.get(session_id)
    
    async def update_session(self, session_id: str, data: Dict[str, Any]):
        """Update session context"""
        if session_id in self.sessions:
            self.sessions[session_id]["context"].update(data)
            self.sessions[session_id]["history"].append({
                "timestamp": datetime.now(),
                "data": data
            })
            self.logger.debug(f"Session updated: {session_id}")
    
    async def delete_session(self, session_id: str):
        """Clean up session"""
        if session_id in self.sessions:
            del self.sessions[session_id]
            self.logger.info(f"Session deleted: {session_id}")


class MemoryBank:
    """
    Long-term memory storage for user profiles and application history.
    Implements course requirement: Long term memory
    """
    
    def __init__(self, storage_path: Path = Path("./memory")):
        self.storage_path = storage_path
        self.storage_path.mkdir(exist_ok=True)
        self.user_profile: Optional[UserProfile] = None
        self.applications: Dict[str, ApplicationRecord] = {}
        self.logger = logging.getLogger(__name__)
    
    async def store_user_profile(self, profile: UserProfile):
        """Store user profile to memory"""
        self.user_profile = profile
        profile_path = self.storage_path / "user_profile.json"
        profile_path.write_text(profile.model_dump_json(indent=2))
        self.logger.info("User profile stored")
    
    async def retrieve_user_profile(self) -> Optional[UserProfile]:
        """Retrieve user profile from memory"""
        if self.user_profile:
            return self.user_profile
        
        profile_path = self.storage_path / "user_profile.json"
        if profile_path.exists():
            self.user_profile = UserProfile.model_validate_json(
                profile_path.read_text()
            )
            self.logger.info("User profile loaded from disk")
        return self.user_profile
    
    async def store_application(self, application: ApplicationRecord):
        """Store application record"""
        self.applications[application.id] = application
        app_path = self.storage_path / f"app_{application.id}.json"
        app_path.write_text(application.model_dump_json(indent=2))
        self.logger.info(f"Application stored: {application.id}")
    
    async def retrieve_applications(
        self, 
        status: Optional[JobStatus] = None
    ) -> List[ApplicationRecord]:
        """Retrieve applications, optionally filtered by status"""
        apps = list(self.applications.values())
        if status:
            apps = [app for app in apps if app.status == status]
        return apps
    
    async def update_application_status(
        self, 
        app_id: str, 
        status: JobStatus,
        notes: str = ""
    ):
        """Update application status"""
        if app_id in self.applications:
            self.applications[app_id].status = status
            self.applications[app_id].updated_at = datetime.now()
            if notes:
                self.applications[app_id].notes += f"\n{notes}"
            await self.store_application(self.applications[app_id])
            self.logger.info(f"Application {app_id} updated to {status}")


# ============================================================================
# OBSERVABILITY: LOGGING, TRACING, METRICS
# ============================================================================

class ObservabilityManager:
    """
    Centralized observability for logging, tracing, and metrics.
    Implements course requirement: Observability
    """
    
    def __init__(self, log_level: str = "INFO"):
        self.setup_logging(log_level)
        self.metrics: Dict[str, int] = {
            "jobs_found": 0,
            "resumes_generated": 0,
            "applications_submitted": 0,
            "follow_ups_sent": 0,
            "errors": 0
        }
        self.traces: List[Dict[str, Any]] = []
    
    def setup_logging(self, log_level: str):
        """Configure structured logging"""
        logging.basicConfig(
            level=getattr(logging, log_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('job_hunt_assistant.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    async def trace_agent_action(
        self, 
        agent_name: str, 
        action: str, 
        input_data: Any,
        output_data: Any,
        duration_ms: float
    ):
        """Trace agent execution for debugging"""
        trace = {
            "timestamp": datetime.now().isoformat(),
            "agent": agent_name,
            "action": action,
            "input": str(input_data)[:200],  # Truncate for storage
            "output": str(output_data)[:200],
            "duration_ms": duration_ms,
        }
        self.traces.append(trace)
        self.logger.debug(f"TRACE: {agent_name}.{action} took {duration_ms}ms")
    
    def increment_metric(self, metric_name: str, value: int = 1):
        """Update metrics counter"""
        if metric_name in self.metrics:
            self.metrics[metric_name] += value
            self.logger.info(f"METRIC: {metric_name} = {self.metrics[metric_name]}")
    
    def get_metrics(self) -> Dict[str, int]:
        """Retrieve all metrics"""
        return self.metrics.copy()
    
    def export_traces(self, output_path: Path = Path("traces.json")):
        """Export traces for analysis"""
        import json
        output_path.write_text(json.dumps(self.traces, indent=2))
        self.logger.info(f"Traces exported to {output_path}")


# ============================================================================
# BASE AGENT CLASS
# ============================================================================

class BaseAgent:
    """
    Abstract base class for all agents.
    Provides common functionality: logging, tracing, error handling
    """
    
    def __init__(
        self, 
        name: str,
        observability: ObservabilityManager,
        memory: MemoryBank
    ):
        self.name = name
        self.observability = observability
        self.memory = memory
        self.logger = logging.getLogger(f"{__name__}.{name}")
    
    async def execute(self, *args, **kwargs) -> Any:
        """
        Execute agent logic with observability.
        Must be implemented by subclasses.
        """
        raise NotImplementedError("Subclasses must implement execute()")
    
    async def _trace_execution(self, action: str, input_data: Any, output_data: Any, duration_ms: float):
        """Internal method to trace execution"""
        await self.observability.trace_agent_action(
            agent_name=self.name,
            action=action,
            input_data=input_data,
            output_data=output_data,
            duration_ms=duration_ms
        )


# ============================================================================
# MAIN ORCHESTRATOR
# ============================================================================

class JobHuntOrchestrator:
    """
    Main orchestrator coordinating all agents.
    Implements course requirement: Multi-agent system with sequential agents
    """
    
    def __init__(
        self,
        user_profile: UserProfile,
        gemini_api_key: Optional[str] = None
    ):
        self.user_profile = user_profile
        self.gemini_api_key = gemini_api_key
        
        # Initialize core services
        self.observability = ObservabilityManager()
        self.memory = MemoryBank()
        self.session_service = InMemorySessionService()
        
        # Will be initialized with actual agents
        self.job_finder_agent = None
        self.resume_tailor_agent = None
        self.application_tracker_agent = None
        self.follow_up_agent = None
        
        self.logger = logging.getLogger(__name__)
        self.logger.info("JobHuntOrchestrator initialized")
    
    async def initialize(self):
        """Initialize all agents and services"""
        # Store user profile in memory
        await self.memory.store_user_profile(self.user_profile)
        
        # Initialize agents (will be implemented in separate files)
        # from agents import JobFinderAgent, ResumeTailorAgent, etc.
        # self.job_finder_agent = JobFinderAgent(...)
        
        self.logger.info("All agents initialized")
    
    async def run_job_search_pipeline(
        self,
        max_jobs: int = 10
    ) -> List[ApplicationRecord]:
        """
        Execute complete job search pipeline:
        1. Find jobs
        2. Tailor resumes
        3. Track applications
        4. Schedule follow-ups
        """
        session_id = f"session_{datetime.now().timestamp()}"
        await self.session_service.create_session(session_id)
        
        try:
            self.logger.info(f"Starting job search pipeline (max_jobs={max_jobs})")
            
            # STEP 1: Find jobs
            self.logger.info("STEP 1: Finding jobs...")
            jobs = await self._find_jobs(max_jobs)
            self.observability.increment_metric("jobs_found", len(jobs))
            
            # STEP 2: Tailor resumes for top matches
            self.logger.info("STEP 2: Tailoring resumes...")
            applications = await self._tailor_resumes(jobs)
            self.observability.increment_metric("resumes_generated", len(applications))
            
            # STEP 3: Track applications
            self.logger.info("STEP 3: Tracking applications...")
            await self._track_applications(applications)
            
            # STEP 4: Schedule follow-ups
            self.logger.info("STEP 4: Scheduling follow-ups...")
            await self._schedule_follow_ups(applications)
            
            self.logger.info(f"Pipeline complete! Processed {len(applications)} applications")
            return applications
            
        except Exception as e:
            self.logger.error(f"Pipeline error: {e}", exc_info=True)
            self.observability.increment_metric("errors")
            raise
        finally:
            await self.session_service.delete_session(session_id)
    
    async def _find_jobs(self, max_jobs: int) -> List[JobPosting]:
        """Step 1: Find relevant jobs"""
        # Placeholder - will be implemented by JobFinderAgent
        self.logger.info("Searching for jobs (placeholder)")
        return []
    
    async def _tailor_resumes(self, jobs: List[JobPosting]) -> List[ApplicationRecord]:
        """Step 2: Generate tailored resumes"""
        # Placeholder - will be implemented by ResumeTailorAgent
        self.logger.info("Tailoring resumes (placeholder)")
        return []
    
    async def _track_applications(self, applications: List[ApplicationRecord]):
        """Step 3: Store applications in memory"""
        for app in applications:
            await self.memory.store_application(app)
    
    async def _schedule_follow_ups(self, applications: List[ApplicationRecord]):
        """Step 4: Schedule follow-up reminders"""
        # Placeholder - will be implemented by FollowUpAgent
        self.logger.info("Scheduling follow-ups (placeholder)")


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Main entry point for the Job Hunt Assistant"""
    
    # Sample user profile
    user_profile = UserProfile(
        name="John Doe",
        email="john.doe@example.com",
        phone="+1-555-0100",
        target_roles=[
            "Software Engineer",
            "Data Scientist", 
            "DevOps Engineer",
            "Cloud Engineer"
        ],
        locations=["Remote", "San Francisco", "New York"],
        experience_years=5,
        skills=[
            "Python", "AWS", "Kubernetes", "Docker",
            "TensorFlow", "React", "Node.js", "CI/CD"
        ],
        education=[
            {
                "degree": "BS Computer Science",
                "institution": "University of Technology",
                "year": "2018"
            }
        ],
        work_experience=[
            {
                "title": "Senior Software Engineer",
                "company": "Tech Corp",
                "duration": "2020-2024",
                "responsibilities": [
                    "Led development of microservices architecture",
                    "Implemented CI/CD pipelines",
                    "Mentored junior developers"
                ]
            }
        ]
    )
    
    # Initialize orchestrator
    orchestrator = JobHuntOrchestrator(
        user_profile=user_profile,
        gemini_api_key="YOUR_GEMINI_API_KEY"  # Replace with actual key
    )
    
    await orchestrator.initialize()
    
    # Run the pipeline
    applications = await orchestrator.run_job_search_pipeline(max_jobs=10)
    
    # Display results
    print(f"\n{'='*60}")
    print(f"JOB HUNT ASSISTANT - RESULTS")
    print(f"{'='*60}")
    print(f"Jobs Found: {orchestrator.observability.metrics['jobs_found']}")
    print(f"Resumes Generated: {orchestrator.observability.metrics['resumes_generated']}")
    print(f"Applications: {len(applications)}")
    print(f"{'='*60}\n")
    
    # Export observability data
    orchestrator.observability.export_traces()


if __name__ == "__main__":
    asyncio.run(main())