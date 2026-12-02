"""
Antigravity Session Watcher
Monitors Antigravity's live transcript.jsonl stream and emits real-time events.
"""
import os
import glob
import json
import time
import queue
import threading
from dataclasses import dataclass

@dataclass
class AgentEvent:
    event_type: str  # 'USER_INPUT', 'THINKING', 'TOOL', 'COMPLETE', 'IDLE'
    title: str
    detail: str
    tool_name: str = ""
    step_index: int = 0
    timestamp: float = 0.0
    user_prompt: str = ""

def find_latest_transcript(base_dir=None):
    if not base_dir:
        base_dir = os.path.expanduser(r"~\.gemini\antigravity\brain")
    pattern = os.path.join(base_dir, "*", ".system_generated", "logs", "transcript.jsonl")
    matches = glob.glob(pattern)
    if not matches:
        return None
    matches.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return matches[0]

class TranscriptWatcher(threading.Thread):
    def __init__(self, event_queue: queue.Queue, transcript_path=None, poll_interval=0.25):
        super().__init__(daemon=True)
        self.event_queue = event_queue
        self.transcript_path = transcript_path or find_latest_transcript()
        self.poll_interval = poll_interval
        self.running = True
        self.last_pos = 0
        self.last_step_index = -1
        self.current_state = "IDLE"

    def run(self):
        # Initial scan: jump to end or parse last few lines to know state
        if not self.transcript_path or not os.path.exists(self.transcript_path):
            self.event_queue.put(AgentEvent(
                event_type="IDLE",
                title="Waiting for Antigravity",
                detail="No active transcript found yet.",
                timestamp=time.time()
            ))
        else:
            self._catch_up_to_end()

        last_dir_check = 0.0
        while self.running:
            # Periodically re-check for newer conversation files (throttled to 5s to eliminate idle CPU spin)
            now = time.time()
            if now - last_dir_check >= 5.0:
                last_dir_check = now
                latest = find_latest_transcript()
                if latest and latest != self.transcript_path:
                    cur_mtime = os.path.getmtime(self.transcript_path) if self.transcript_path and os.path.exists(self.transcript_path) else 0.0
                    new_mtime = os.path.getmtime(latest) if os.path.exists(latest) else 0.0
                    # Only switch if current transcript is missing, or if new conversation was started after current was idle for > 15s
                    if not self.transcript_path or not os.path.exists(self.transcript_path) or (new_mtime - cur_mtime > 8.0 and now - cur_mtime > 15.0):
                        self.transcript_path = latest
                        self._catch_up_to_end()

            if self.transcript_path and os.path.exists(self.transcript_path):
                self._read_new_lines()

            time.sleep(self.poll_interval)

    def _catch_up_to_end(self):
        try:
            with open(self.transcript_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
                self.last_pos = f.tell()
                if lines:
                    try:
                        last_obj = json.loads(lines[-1].strip())
                        self.last_step_index = max(self.last_step_index, last_obj.get("step_index", 0))
                    except Exception:
                        pass
                    # Pre-load last user prompt from history
                    import re
                    for l in reversed(lines):
                        if '"type": "USER_INPUT"' in l or '"type":"USER_INPUT"' in l:
                            try:
                                u_obj = json.loads(l.strip())
                                c = u_obj.get("content", "")
                                if "<USER_REQUEST>" in c:
                                    c = c.split("<USER_REQUEST>")[1].split("</USER_REQUEST>")[0]
                                c = re.sub(r"<[^>]+>", "", c).strip()
                                self.last_user_prompt = c
                                break
                            except Exception:
                                pass
        except Exception:
            pass

    def _read_new_lines(self):
        try:
            file_size = os.path.getsize(self.transcript_path)
            if file_size < self.last_pos:
                # File was truncated or rotated
                self.last_pos = 0
                self.last_step_index = -1

            with open(self.transcript_path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(self.last_pos)
                while True:
                    cur_pos = f.tell()
                    raw_line = f.readline()
                    if not raw_line:
                        break
                    if not raw_line.endswith("\n") and f.tell() < file_size:
                        f.seek(cur_pos)
                        break

                    line = raw_line.strip()
                    if not line:
                        self.last_pos = f.tell()
                        continue
                    try:
                        obj = json.loads(line)
                        self._process_entry(obj)
                        self.last_pos = f.tell()
                    except json.JSONDecodeError:
                        if f.tell() < file_size:
                            f.seek(cur_pos)
                            break
                        self.last_pos = f.tell()
        except Exception:
            pass

    def _process_entry(self, obj, is_catchup=False):
        step_idx = obj.get("step_index", 0)
        source = obj.get("source", "")
        entry_type = obj.get("type", "")
        status = obj.get("status", "")
        tool_calls = obj.get("tool_calls", [])
        content = obj.get("content", "")
        thinking = obj.get("thinking", "")

        # Strict step ordering: ignore duplicate or already-processed past steps
        if step_idx > 0:
            if step_idx <= self.last_step_index:
                return
            self.last_step_index = step_idx

        now = time.time()

        if entry_type == "USER_INPUT":
            # Extract first sentence or snippet of user query
            import re
            prompt = content.strip()
            if "<USER_REQUEST>" in prompt:
                try:
                    prompt = prompt.split("<USER_REQUEST>")[1].split("</USER_REQUEST>")[0].strip()
                except Exception:
                    pass
            clean_p = re.sub(r"<[^>]+>", "", prompt).strip()
            self.last_user_prompt = clean_p
            first_line = clean_p.splitlines()[0] if clean_p else "New task received"
            if len(first_line) > 38:
                first_line = first_line[:35] + "..."

            self.current_state = "USER_INPUT"
            self.event_queue.put(AgentEvent(
                event_type="USER_INPUT",
                title="Prompt Received",
                detail=first_line,
                step_index=step_idx,
                timestamp=now,
                user_prompt=clean_p
            ))

        elif entry_type == "PLANNER_RESPONSE":
            if tool_calls:
                tc = tool_calls[0]
                t_name = tc.get("name", "tool")
                args = tc.get("args", {})
                
                # Format friendly action name
                summary = ""
                diff_detail = ""
                event_type = "TOOL"

                if isinstance(args, dict):
                    if "toolSummary" in args:
                        summary = str(args["toolSummary"]).strip('"\'')
                    
                    if t_name == "edit_file":
                        p = str(args.get("Path", "")).strip('"\'')
                        fname = os.path.basename(p) or p
                        target = str(args.get("Target", ""))
                        repl = str(args.get("Replacement", ""))
                        del_lines = len(target.splitlines()) if target else 0
                        add_lines = len(repl.splitlines()) if repl else 0
                        event_type = "FILE_DIFF"
                        summary = f"📝 {fname}"
                        diff_detail = f"(+{add_lines} / -{del_lines})"

                    elif t_name == "write_file":
                        p = str(args.get("Path", "")).strip('"\'')
                        fname = os.path.basename(p) or p
                        content_arg = str(args.get("Content", ""))
                        lines = len(content_arg.splitlines()) if content_arg else 0
                        event_type = "FILE_DIFF"
                        summary = f"📝 {fname}"
                        diff_detail = f"(+{lines} lines)"

                    elif t_name == "run_command":
                        event_type = "TERMINAL_RUN"
                        cmd_line = str(args.get("CommandLine", "")).strip('"\'')
                        summary = f"⚡ {summary or 'Running Shell'}"
                        diff_detail = cmd_line[:32] + "..." if len(cmd_line) > 32 else cmd_line

                    elif t_name == "invoke_subagent":
                        event_type = "SUBAGENT_SPAWN"
                        role = str(args.get("Role", "Researcher")).strip('"\'')
                        summary = f"👥 Subagent: {role}"
                        diff_detail = str(args.get("Prompt", ""))[:32] + "..."

                    elif "Path" in args:
                        p = str(args["Path"]).strip('"\'')
                        diff_detail = os.path.basename(p) or p
                    elif "CommandLine" in args:
                        cmd = str(args["CommandLine"]).strip('"\'')
                        diff_detail = cmd[:32] + "..." if len(cmd) > 32 else cmd
                    elif "query" in args:
                        diff_detail = f'"{str(args["query"]).strip(chr(34))[:28]}"'
                
                detail = diff_detail if diff_detail else summary
                self.current_state = event_type
                self.event_queue.put(AgentEvent(
                    event_type=event_type,
                    title=summary if summary else f"Running: {t_name}",
                    detail=detail,
                    tool_name=t_name,
                    step_index=step_idx,
                    timestamp=now
                ))
            elif not tool_calls and (content or status == "DONE") and not thinking:
                # Final response without tools indicates turn completion
                snippet = content.strip() if content else "All tasks finished"
                first_line = snippet.splitlines()[0] if snippet else "All tasks finished"
                if len(first_line) > 40:
                    first_line = first_line[:37] + "..."
                
                self.current_state = "COMPLETE"
                self.event_queue.put(AgentEvent(
                    event_type="COMPLETE",
                    title="🎉 Work Done!",
                    detail=first_line,
                    step_index=step_idx,
                    timestamp=now,
                    user_prompt=getattr(self, "last_user_prompt", "")
                ))
            elif thinking and not tool_calls:
                # Agent is reasoning
                self.current_state = "THINKING"
                self.event_queue.put(AgentEvent(
                    event_type="THINKING",
                    title="Thinking...",
                    detail="Analyzing context & formulating response",
                    step_index=step_idx,
                    timestamp=now
                ))
        elif entry_type == "GENERIC" and source == "MODEL":
            # Check terminal execution exit code
            if "exited with code 0" in content:
                self.event_queue.put(AgentEvent(
                    event_type="TERMINAL_PASS",
                    title="✓ Tests & Shell Passed",
                    detail="Exit code 0",
                    step_index=step_idx,
                    timestamp=now
                ))
            elif "exited with code" in content and "code 0" not in content:
                self.event_queue.put(AgentEvent(
                    event_type="TERMINAL_FAIL",
                    title="✕ Command Failed",
                    detail="Non-zero exit code",
                    step_index=step_idx,
                    timestamp=now
                ))
