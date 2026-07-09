from typing import List, Dict, Any
from .models import AgentResponseContract

class ResponseMerger:
    """
    Step 5: Response Merge. Harmonizes tone across technical boundaries and 
    formats structured JSON outputs into clean, readable terminal text layout.
    """
    def merge(self, agents_output: List[AgentResponseContract]) -> Dict[str, Any]:
        unified_narrative = ""
        extracted_data = {}

        for entry in agents_output:
            extracted_data[entry.agent] = entry.output
            
            # --- Live Resume Agent Formatting ---
            if entry.agent == "resume_agent":
                ats = entry.output.get('ats_breakdown', {})
                score = ats.get('overall_score', 0)
                missing_kw = entry.output.get('missing_keywords', [])
                feedback = entry.output.get('structural_feedback', [])
                rewrites = entry.output.get('bullet_point_rewrites', [])
                
                unified_narrative += f"\n📊 RESUME ANALYSIS REPORT\n"
                unified_narrative += f"   Overall ATS Score: {score}/100\n"
                unified_narrative += f"   - Keyword Match: {ats.get('keyword_match_score', 0)}/100\n"
                unified_narrative += f"   - Formatting: {ats.get('formatting_score', 0)}/100\n"
                unified_narrative += f"   - Impact Metrics: {ats.get('impact_metrics_score', 0)}/100\n\n"
                
                if missing_kw:
                    unified_narrative += f"🔑 MISSING KEYWORDS TO ADD:\n"
                    unified_narrative += f"   {', '.join(missing_kw)}\n\n"
                    
                if feedback:
                    unified_narrative += "🏗️ STRUCTURAL FEEDBACK:\n"
                    for f in feedback:
                        unified_narrative += f"   * {f}\n"
                    unified_narrative += "\n"
                    
                if rewrites:
                    unified_narrative += "✍️ BULLET POINT REWRITES:\n"
                    for r in rewrites:
                        unified_narrative += f"   [Original]  {r.get('original')}\n"
                        unified_narrative += f"   [Optimized] {r.get('rewritten')}\n"
                        unified_narrative += f"   [Why]       {r.get('justification')}\n\n"

            # --- Live Skill Gap Agent Formatting ---
            elif entry.agent == "skill_gap_agent":
                gaps = entry.output.get('analyzed_gaps', [])
                focus = entry.output.get('primary_focus_area', 'Unknown')
                hours = entry.output.get('estimated_learning_hours', 0)
                
                unified_narrative += f"\n🎯 SKILL GAP ANALYSIS\n"
                unified_narrative += f"   Primary Focus Area: {focus}\n"
                unified_narrative += f"   Estimated Time to Bridge Gaps: ~{hours} hours\n\n"
                unified_narrative += f"   PRIORITIZED TECHNICAL GAPS:\n"
                
                for gap in gaps:
                    crit = gap.get('criticality', 'Low').upper()
                    if crit == "HIGH":
                        icon = "🔴"
                    elif crit == "MEDIUM":
                        icon = "🟡"
                    else:
                        icon = "🟢"
                        
                    unified_narrative += f"   {icon} [{crit}] {gap.get('skill_name')} ({gap.get('category')})\n"
                    unified_narrative += f"       Why: {gap.get('reasoning')}\n\n"

            # --- Live Learning Agent Formatting ---
            elif entry.agent == "learning_agent":
                focus = entry.output.get('focus_area', 'General Study')
                schedule = entry.output.get('daily_schedule', [])
                capstone = entry.output.get('capstone_project', 'Not specified')
                
                unified_narrative += f"\n📚 ACCELERATED LEARNING ROADMAP\n"
                unified_narrative += f"   Focus Area: {focus}\n\n"
                
                for task in schedule:
                    unified_narrative += f"   📅 {task.get('day')} - {task.get('topic')} ({task.get('estimated_hours')} hrs)\n"
                    unified_narrative += f"      Action: {task.get('action_item')}\n\n"
                    
                unified_narrative += f"   🚀 CAPSTONE PROJECT:\n"
                unified_narrative += f"      {capstone}\n\n"

            # --- Mock Phase 1 Agents Formatting (Fallback) ---
            elif entry.agent == "interview_agent":
                unified_narrative += f"\n🎙️ MOCK INTERVIEW REVIEW\n"
                unified_narrative += f"   Technical Score: {entry.output.get('score')}%\n"
                unified_narrative += f"   Feedback: {entry.output.get('evaluation')}\n"

        return {
            "narrative": unified_narrative.strip(),
            "raw_payloads": extracted_data
        }