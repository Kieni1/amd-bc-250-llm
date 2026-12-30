"""Completion checks for Advanced and Advanced Structured."""

ADVANCED = {"bc250-office-advanced", "bc250-office-advanced-structured"}
WARNING = (
    "Keine vollständige Antwort. Bitte die Aufgabe aufteilen oder präzisieren. / "
    "Réponse incomplète. Veuillez diviser ou préciser la demande."
)


class Filter:
    async def outlet(self, body: dict) -> dict:
        if body.get("model") not in ADVANCED:
            return body
        for reply in reversed(body.get("messages") or []):
            if reply.get("role") != "assistant" or (body.get("id") and reply.get("id") and reply["id"] != body["id"]):
                continue
            texts = [p.get("text") or "" for item in reply.get("output") or [] if item.get("type") == "message"
                     for p in item.get("content") or [] if p.get("type") == "output_text"]
            visible = "".join(texts) if reply.get("output") else reply.get("content")
            usage = reply.get("usage") or (reply.get("info") or {}).get("usage") or {}
            at_limit = any(isinstance(usage.get(key), (int, float)) and usage[key] >= 6144
                           for key in ("completion_tokens", "output_tokens", "eval_count"))
            if (at_limit or reply.get("finish_reason") in ("length", "max_tokens", "error", "cancelled")
                    or not (visible or "").strip()):
                # Do not present partial JSON as usable data or reasoning as a final answer.
                reply["content"] = WARNING
                reply["output"] = [{"type": "message", "role": "assistant", "status": "completed",
                                    "content": [{"type": "output_text", "text": WARNING}]}]
            break
        return body
