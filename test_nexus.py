import os, sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from brain import NexusBrain

def test_app():
    print("[TEST] Initializing NexusBrain...")
    brain = NexusBrain()
    
    status = brain.get_status()
    print(f"[TEST] Brain Status: {status}")
    
    if not status.get("openrouter") and not status.get("gemini") and not status.get("ollama"):
        print("[TEST] No AI configured. Cannot test tool execution.")
        return

    print("[TEST] Sending test message: 'open calculator'")
    try:
        response, actions = brain.process("open calculator")
        print(f"[TEST] Response: {response}")
        print(f"[TEST] Actions: {actions}")
        
        # Verify if open_app was called
        success = False
        for action in actions:
            if action.get("tool") == "open_app" and "calc" in action.get("args", {}).get("app_name", "").lower():
                print("[TEST] OK: open_app was successfully called!")
                success = True
                break
                
        if not success:
            print("[TEST] WARN: open_app was not in the actions. Let's see what it did instead.")
            
    except Exception as e:
        print(f"[TEST] ERROR during process: {e}")

if __name__ == "__main__":
    test_app()
