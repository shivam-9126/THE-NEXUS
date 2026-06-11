"""
agent_tools.py — Autonomous Web Agent for NEXUS.
Chains multiple web searches and page reads to autonomously
research, find downloads, and prepare installation commands.
All destructive actions require user confirmation.
"""
import json, os


def autonomous_web_task(goal: str) -> dict:
    """
    Execute an autonomous multi-step web research task.
    Searches the web, reads pages, and compiles a comprehensive answer.
    For install/download tasks, prepares commands but does NOT execute them.
    
    Returns a structured result with findings and any proposed actions.
    """
    from tools.web_tools import web_search, web_fetch_page
    
    steps = []
    findings = []
    proposed_actions = []
    
    try:
        # Step 1: Initial search
        steps.append({"step": 1, "action": "web_search", "query": goal})
        search_result = web_search(goal, max_results=5)
        
        if search_result.get("error"):
            return {"error": search_result["error"], "steps": steps}
        
        results = search_result.get("results", [])
        if not results:
            return {"error": "No search results found.", "steps": steps}
        
        # Collect snippets as initial findings
        for r in results[:3]:
            findings.append({
                "source": r.get("title", "Unknown"),
                "url": r.get("url", ""),
                "info": r.get("snippet", ""),
            })
        
        # Step 2: Fetch top 2 pages for detailed info
        for i, r in enumerate(results[:2]):
            url = r.get("url", "")
            if not url:
                continue
            steps.append({"step": 2 + i, "action": "web_fetch_page", "url": url})
            page = web_fetch_page(url, max_chars=3000)
            if page.get("content"):
                findings.append({
                    "source": r.get("title", url),
                    "url": url,
                    "info": page["content"][:1500],
                })
        
        # Step 3: Detect if this is an install/download task
        goal_lower = goal.lower()
        is_install = any(kw in goal_lower for kw in [
            "install", "download", "setup", "get", "pip install",
            "winget", "npm install", "apt install"
        ])
        
        if is_install:
            # Search for specific install instructions
            install_query = f"how to install {goal} on Windows command line"
            steps.append({"step": len(steps) + 1, "action": "web_search", "query": install_query})
            install_search = web_search(install_query, max_results=3)
            
            if install_search.get("results"):
                for r in install_search["results"][:2]:
                    findings.append({
                        "source": r.get("title", "Install guide"),
                        "url": r.get("url", ""),
                        "info": r.get("snippet", ""),
                    })
                
                # Try to extract install commands from findings
                all_text = " ".join(f["info"] for f in findings)
                commands = _extract_install_commands(all_text, goal)
                for cmd in commands:
                    proposed_actions.append({
                        "type": "command",
                        "command": cmd,
                        "requires_approval": True,
                        "description": f"Install command for: {goal}",
                    })
        
        # Compile summary
        summary_parts = []
        for f in findings[:5]:
            info = f["info"][:300] if f["info"] else ""
            if info:
                summary_parts.append(f"**{f['source']}**: {info}")
        
        summary = "\n\n".join(summary_parts) if summary_parts else "No detailed information found."
        
        return {
            "goal": goal,
            "summary": summary[:3000],
            "findings_count": len(findings),
            "steps_taken": len(steps),
            "proposed_actions": proposed_actions if proposed_actions else None,
            "sources": [f["url"] for f in findings if f.get("url")][:5],
        }
    
    except Exception as e:
        return {"error": f"Agent task failed: {str(e)}", "steps": steps}


def _extract_install_commands(text: str, goal: str) -> list:
    """
    Try to extract install commands from text content.
    Looks for common patterns like pip install, winget install, npm install, etc.
    """
    import re
    commands = []
    
    patterns = [
        r'(pip\s+install\s+[\w\-\.\[\]]+(?:\s*[\w\-\.\[\]]+)*)',
        r'(winget\s+install\s+[\w\-\.]+(?:\s+[\w\-\.]+)*)',
        r'(npm\s+install\s+(?:-g\s+)?[\w\-\.@/]+)',
        r'(choco\s+install\s+[\w\-\.]+)',
        r'(scoop\s+install\s+[\w\-\.]+)',
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for m in matches:
            cmd = m.strip()
            if cmd and cmd not in commands and len(cmd) < 200:
                commands.append(cmd)
    
    # Deduplicate
    return list(dict.fromkeys(commands))[:5]
