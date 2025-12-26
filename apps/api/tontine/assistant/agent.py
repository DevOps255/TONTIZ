"""Read-only agent: Gemini picks which account data to fetch, then answers.

Member names are replaced by codes (M1, M2...) before anything leaves the server.
"""

import os
import re

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
SYSTEM = (
    "Tu aides le gérant d'une tontine. Réponds en français simple et court. "
    "Les membres sont désignés par des codes M1, M2. Utilise les outils pour "
    "obtenir les faits et n'invente rien. Tu ne peux rien modifier."
)
TOOLS = [{"functionDeclarations": [
    {"name": "current_round",
     "description": "Tour en cours, bénéficiaire, cotisation et qui a payé."},
    {"name": "member_history",
     "description": "Tous les paiements d'un membre.",
     "parameters": {"type": "object", "required": ["code"],
                    "properties": {"code": {"type": "string"}}}},
]}]

def generate(payload: dict) -> dict:
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    res = httpx.post(URL.format(model), json=payload, timeout=30,
                     headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    res.raise_for_status()
    return res.json()["candidates"][0]["content"]

def pseudonymize(text: str, names: list[str]) -> str:
    # Longest names first so that "Ama Kofi" is not split by "Ama"
    for i, name in sorted(enumerate(names, 1), key=lambda x: -len(x[1])):
        pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
        text = re.sub(pattern, f"M{i}", text, flags=re.IGNORECASE)
    return text

def restore(text: str, names: list[str]) -> str:
    def name_of(match: re.Match) -> str:
        i = int(match[1])
        return names[i - 1] if 0 < i <= len(names) else match[0]

    return re.sub(r"\bM(\d+)\b", name_of, text)

def answer(question: str, names: list[str], tools: dict) -> str:
    contents = [{"role": "user",
                 "parts": [{"text": pseudonymize(question, names)}]}]
    # Bounded loop: a confused model cannot burn the quota
    for _ in range(4):
        reply = generate({"systemInstruction": {"parts": [{"text": SYSTEM}]},
                          "contents": contents, "tools": TOOLS})
        parts = reply.get("parts", [])
        calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not calls:
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            return restore(text, names)
        results = []
        for call in calls:
            tool = tools.get(call["name"])
            data = tool(call.get("args") or {}) if tool else {"error": "inconnu"}
            result = {"name": call["name"], "response": {"result": data}}
            if "id" in call:
                result["id"] = call["id"]
            results.append({"functionResponse": result})
        # The model turn goes back unchanged: it carries thought signatures
        contents += [reply, {"role": "user", "parts": results}]
    return "Je n'ai pas trouvé la réponse."
