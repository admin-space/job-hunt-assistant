"""
Application Tracker & Follow-up Agents
Manages application lifecycle and automated follow-ups.
Implements: Loop agents, Email tools, State management
"""

import asyncio
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import google.generativeai as genai

from main_orchestrator import (
    BaseAgent, ApplicationRecord, JobStatus,
    ObservabilityManager, MemoryBank
)


class EmailTool:
    """
    Custom email tool for sending applications and follow-ups.
    Implements course requirement: Custom tools
    """
    
    def __init__(
        self,
        smtp_server: str = "smtp.gmail.com",
        smtp_port: int = 587,
        sender_email: Optional[str] = None,
        sender_password: Optional[str] = None
    ):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.sender_email = sender_email
        self.sender_password = sender_password
    
    async def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        attachments: Optional[List[str]] = None
    ) -> bool:
        """
        Send email with optional attachments.
        
        Note: For production, configure with actual SMTP credentials.
        For demo, we'll simulate sending.
        """
        try:
            # In production, use actual SMTP
            # msg = MIMEMultipart()
            # msg['From'] = self.sender_email
            # msg['To'] = to_email
            # msg['Subject'] = subject
            # msg.attach(MIMEText(body, 'plain'))
            
            # For demo: simulate email sending
            print(f"\n{'='*60}")
            print(f"📧 EMAIL SENT (SIMULATED)")
            print(f"{'='*60}")
            print(f"To: {to_email}")
            print(f"Subject: {subject}")
            print(f"Body Preview: {body[:100]}...")
            if attachments:
                print(f"Attachments: {', '.join(attachments)}")
            print(f"{'='*60}\n")
            
            return True
            
        except Exception as e:
            print(f"Error sending email: {e}")
            return False


class ApplicationTrackerAgent(BaseAgent):
    """
    Tracks application status and manages lifecycle.
    Implements: State management, Database operations
    """
    
    def __init__(
        self,
        observability: ObservabilityManager,
        memory: MemoryBank
    ):
        super().__init__(
            name="ApplicationTrackerAgent",
            observability=observability,
            memory=memory
        )
    
    async def execute(
        self,
        applications: List[ApplicationRecord]
    ) -> Dict[str, Any]:
        """
        Track and store applications in memory bank.
        
        Args:
            applications: List of applications to track
            
        Returns:
            Summary statistics
        """
        start_time = datetime.now()
        
        try:
            self.logger.info(f"Tracking {len(applications)} applications")
            
            # Store each application in memory
            for app in applications:
                await self.memory.store_application(app)
            
            # Generate statistics
            stats = await self._generate_statistics()
            
            # Log execution
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            await self._trace_execution(
                action="track_applications",
                input_data={"count": len(applications)},
                output_data=stats,
                duration_ms=duration_ms
            )
            
            self.logger.info(f"Tracking complete: {stats}")
            return stats
            
        except Exception as e:
            self.logger.error(f"Error tracking applications: {e}", exc_info=True)
            self.observability.increment_metric("errors")
            raise
    
    async def update_status(
        self,
        app_id: str,
        new_status: JobStatus,
        notes: str = ""
    ):
        """Update application status"""
        try:
            await self.memory.update_application_status(
                app_id=app_id,
                status=new_status,
                notes=notes
            )
            
            self.logger.info(f"Application {app_id} updated to {new_status}")
            
            # Update metrics
            if new_status == JobStatus.APPLIED:
                self.observability.increment_metric("applications_submitted")
            elif new_status == JobStatus.INTERVIEW_SCHEDULED:
                self.observability.increment_metric("interviews_scheduled", 1)
            elif new_status == JobStatus.OFFER:
                self.observability.increment_metric("offers_received", 1)
                
        except Exception as e:
            self.logger.error(f"Error updating status: {e}")
            raise
    
    async def _generate_statistics(self) -> Dict[str, Any]:
        """Generate application statistics"""
        all_apps = await self.memory.retrieve_applications()
        
        stats = {
            "total_applications": len(all_apps),
            "by_status": {},
            "by_company": {},
            "avg_match_score": 0.0
        }
        
        # Count by status
        for status in JobStatus:
            count = len([app for app in all_apps if app.status == status])
            stats["by_status"][status.value] = count
        
        # Count by company
        companies = {}
        total_score = 0.0
        for app in all_apps:
            company = app.job_posting.company
            companies[company] = companies.get(company, 0) + 1
            total_score += app.job_posting.match_score
        
        stats["by_company"] = companies
        stats["avg_match_score"] = (
            total_score / len(all_apps) if all_apps else 0.0
        )
        
        return stats
    
    async def get_applications_needing_followup(
        self,
        days_since_applied: int = 7
    ) -> List[ApplicationRecord]:
        """Find applications that need follow-up"""
        all_apps = await self.memory.retrieve_applications(
            status=JobStatus.APPLIED
        )
        
        cutoff_date = datetime.now() - timedelta(days=days_since_applied)
        
        needs_followup = [
            app for app in all_apps
            if app.applied_date and app.applied_date < cutoff_date
            and (not app.last_follow_up or app.last_follow_up < cutoff_date)
        ]
        
        return needs_followup


class FollowUpAgent(BaseAgent):
    """
    Generates and sends follow-up emails.
    Implements: Loop agents, Email automation, Gemini integration
    """
    
    def __init__(
        self,
        observability: ObservabilityManager,
        memory: MemoryBank,
        gemini_api_key: str,
        email_tool: EmailTool
    ):
        super().__init__(
            name="FollowUpAgent",
            observability=observability,
            memory=memory
        )
        
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
        self.email_tool = email_tool
    
    async def execute(
        self,
        applications: List[ApplicationRecord],
        days_after_application: int = 7
    ) -> int:
        """
        Send follow-up emails for applications.
        Implements: Loop agents - continuously monitors and follows up
        
        Args:
            applications: Applications to follow up on
            days_after_application: Days to wait before following up
            
        Returns:
            Number of follow-ups sent
        """
        start_time = datetime.now()
        
        try:
            self.logger.info(f"Processing {len(applications)} applications for follow-up")
            
            followups_sent = 0
            
            for app in applications:
                try:
                    # Check if follow-up is needed
                    if not self._should_followup(app, days_after_application):
                        continue
                    
                    # Generate follow-up email
                    email_content = await self._generate_followup_email(app)
                    
                    # Send email (simulated)
                    success = await self.email_tool.send_email(
                        to_email=f"hr@{app.job_posting.company.lower().replace(' ', '')}.com",
                        subject=f"Following up on {app.job_posting.title} Application",
                        body=email_content,
                        attachments=None
                    )
                    
                    if success:
                        # Update application record
                        app.last_follow_up = datetime.now()
                        app.notes += f"\nFollow-up sent on {datetime.now().strftime('%Y-%m-%d')}"
                        await self.memory.store_application(app)
                        
                        followups_sent += 1
                        self.observability.increment_metric("follow_ups_sent")
                    
                except Exception as e:
                    self.logger.error(f"Error following up on {app.id}: {e}")
                    continue
            
            # Log execution
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            await self._trace_execution(
                action="send_followups",
                input_data={"applications": len(applications)},
                output_data={"followups_sent": followups_sent},
                duration_ms=duration_ms
            )
            
            self.logger.info(f"Sent {followups_sent} follow-up emails")
            return followups_sent
            
        except Exception as e:
            self.logger.error(f"Error in follow-up agent: {e}", exc_info=True)
            self.observability.increment_metric("errors")
            raise
    
    def _should_followup(
        self,
        app: ApplicationRecord,
        days_after: int
    ) -> bool:
        """Determine if follow-up is needed"""
        
        # Only follow up on applied applications
        if app.status != JobStatus.APPLIED:
            return False
        
        # Check if application date exists
        if not app.applied_date:
            return False
        
        # Check if enough days have passed
        days_since_applied = (datetime.now() - app.applied_date).days
        if days_since_applied < days_after:
            return False
        
        # Check if already followed up recently
        if app.last_follow_up:
            days_since_followup = (datetime.now() - app.last_follow_up).days
            if days_since_followup < days_after:
                return False
        
        return True
    
    async def _generate_followup_email(
        self,
        app: ApplicationRecord
    ) -> str:
        """Generate personalized follow-up email using Gemini"""
        
        user_profile = await self.memory.retrieve_user_profile()
        
        prompt = f"""
Write a professional follow-up email for a job application.

CONTEXT:
- Applicant: {user_profile.name}
- Position: {app.job_posting.title}
- Company: {app.job_posting.company}
- Applied: {app.applied_date.strftime('%B %d, %Y') if app.applied_date else 'Recently'}

REQUIREMENTS:
- Professional and courteous tone
- Express continued interest
- Briefly mention relevant qualifications
- Ask about next steps
- Keep it concise (3-4 paragraphs)

Return ONLY the email body text, no subject line or extra formatting.
"""
        
        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=512,
                )
            )
            
            return response.text.strip()
            
        except Exception as e:
            self.logger.error(f"Error generating follow-up: {e}")
            return self._fallback_followup_email(app, user_profile)
    
    def _fallback_followup_email(
        self,
        app: ApplicationRecord,
        user_profile
    ) -> str:
        """Fallback follow-up email template"""
        return f"""Dear Hiring Manager,

I hope this email finds you well. I wanted to follow up on my application for the {app.job_posting.title} position at {app.job_posting.company}, which I submitted on {app.applied_date.strftime('%B %d, %Y') if app.applied_date else 'recently'}.

I remain very interested in this opportunity and believe my {user_profile.experience_years} years of experience in {', '.join(user_profile.skills[:2])} would make me a strong fit for your team.

I would appreciate any update you can provide on the status of my application. Please let me know if you need any additional information from me.

Thank you for your time and consideration.

Best regards,
{user_profile.name}
{user_profile.email}
"""


class SchedulerAgent(BaseAgent):
    """
    Continuous monitoring and scheduling agent.
    Implements: Loop agents, Long-running operations
    """
    
    def __init__(
        self,
        observability: ObservabilityManager,
        memory: MemoryBank,
        tracker_agent: ApplicationTrackerAgent,
        followup_agent: FollowUpAgent
    ):
        super().__init__(
            name="SchedulerAgent",
            observability=observability,
            memory=memory
        )
        
        self.tracker_agent = tracker_agent
        self.followup_agent = followup_agent
        self.running = False
    
    async def execute(
        self,
        check_interval_hours: int = 24,
        followup_days: int = 7
    ):
        """
        Continuously monitor applications and trigger follow-ups.
        Implements: Long-running operations, Loop agents
        
        Args:
            check_interval_hours: Hours between checks
            followup_days: Days to wait before follow-up
        """
        self.running = True
        self.logger.info(
            f"Scheduler started: checking every {check_interval_hours}h, "
            f"following up after {followup_days} days"
        )
        
        while self.running:
            try:
                # Find applications needing follow-up
                apps_needing_followup = (
                    await self.tracker_agent.get_applications_needing_followup(
                        days_since_applied=followup_days
                    )
                )
                
                if apps_needing_followup:
                    self.logger.info(
                        f"Found {len(apps_needing_followup)} applications "
                        f"needing follow-up"
                    )
                    
                    # Send follow-ups
                    await self.followup_agent.execute(
                        applications=apps_needing_followup,
                        days_after_application=followup_days
                    )
                
                # Wait for next check
                await asyncio.sleep(check_interval_hours * 3600)
                
            except Exception as e:
                self.logger.error(f"Error in scheduler loop: {e}", exc_info=True)
                await asyncio.sleep(300)  # Wait 5 minutes on error
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False
        self.logger.info("Scheduler stopped")


# ============================================================================
# TESTING
# ============================================================================

async def test_tracker_and_followup():
    """Test tracker and follow-up agents"""
    from main_orchestrator import (
        UserProfile, JobPosting, ApplicationRecord, JobStatus,
        ObservabilityManager, MemoryBank
    )
    from datetime import datetime, timedelta
    
    # Setup
    observability = ObservabilityManager()
    memory = MemoryBank()
    
    user_profile = UserProfile(
        name="Test User",
        email="test@example.com",
        phone="+1-555-0100",
        target_roles=["Software Engineer"],
        locations=["Remote"],
        experience_years=5,
        skills=["Python", "AWS"]
    )
    
    await memory.store_user_profile(user_profile)
    
    # Create mock applications
    mock_apps = [
        ApplicationRecord(
            id=f"app_{i}",
            job_posting=JobPosting(
                job_id=f"job_{i}",
                title="Software Engineer",
                company=f"Company {i}",
                location="Remote",
                description="Great opportunity",
                url=f"https://example.com/job{i}",
                match_score=0.8
            ),
            status=JobStatus.APPLIED,
            applied_date=datetime.now() - timedelta(days=8),
            tailored_resume_path=f"/path/to/resume_{i}.pdf"
        )
        for i in range(3)
    ]
    
    # Test Application Tracker
    tracker = ApplicationTrackerAgent(
        observability=observability,
        memory=memory
    )
    
    stats = await tracker.execute(mock_apps)
    print(f"\n{'='*60}")
    print(f"TRACKER AGENT - STATISTICS")
    print(f"{'='*60}")
    print(f"Total Applications: {stats['total_applications']}")
    print(f"By Status: {stats['by_status']}")
    print(f"Average Match Score: {stats['avg_match_score']:.2%}")
    print(f"{'='*60}\n")
    
    # Test Follow-up Agent
    email_tool = EmailTool()
    followup = FollowUpAgent(
        observability=observability,
        memory=memory,
        gemini_api_key="your api key",
        email_tool=email_tool
    )
    
    followups_sent = await followup.execute(
        applications=mock_apps,
        days_after_application=7
    )
    
    print(f"\n{'='*60}")
    print(f"FOLLOW-UP AGENT - RESULTS")
    print(f"{'='*60}")
    print(f"Follow-ups Sent: {followups_sent}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(test_tracker_and_followup())