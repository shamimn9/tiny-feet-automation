import hashlib, json
from datetime import datetime


def create_script(topic, source_url=""):
    sid = hashlib.sha1(topic.encode("utf-8")).hexdigest()[:8]
    # Mixed speaking style: conversational Pakistani Roman Urdu with familiar
    # English technical terms retained for natural pronunciation.
    narration = [
        f"Assalam o alaikum! Kya aap ne {topic} ke baare mein socha hai? Aaj isay simple examples ke saath samajhte hain.",
        f"Sab se pehle, {topic} ka basic concept samajhna zaroori hai. Isay hum Artificial Intelligence, yaani AI, ke context mein dekhte hain.",
        "AI ko ek smart assistant ki tarah samjhein. Isay data milta hai, yeh patterns identify karti hai, aur phir ek possible result ya recommendation deti hai.",
        "Misal ke taur par, aap ke phone ka voice assistant aap ki command sun kar information search karta hai. Yeh AI ka ek everyday use case hai.",
        "Lekin yaad rakhein: AI ka jawab hamesha correct nahi hota. Important information ko trusted sources se cross-check karna chahiye.",
        "Ab aap batayein: aap AI ko kis kaam ke liye use karte hain? Comments mein share karein, aur mazeed explainers ke liye follow karein.",
    ]
    scenes = [
        {"text": "Aaj ka sawal", "visual": "animated title", "kind": "robot", "subtitle": narration[0]},
        {"text": "Bunyadi concept", "visual": "topic illustration", "kind": "network", "subtitle": narration[1]},
        {"text": "Asaan example", "visual": "simple infographic", "kind": "flow", "subtitle": narration[2]},
        {"text": "Real-life istemal", "visual": "application illustration", "kind": "phone", "subtitle": narration[3]},
        {"text": "Tasdeeq zaroori hai", "visual": "fact check illustration", "kind": "verify", "subtitle": narration[4]},
        {"text": "Aap ki raye?", "visual": "closing comment card", "kind": "closing", "subtitle": narration[5]},
    ]
    return {
        "id": sid, "topic": topic, "language": "ur-Latn",
        "voice_style": "male-mixed",
        "speaking_style": "Pakistani Roman Urdu with English technical terms",
        "created_at": datetime.now().astimezone().isoformat(),
        "source_url": source_url, "title": f"{topic} | Asaan Roman Urdu mein",
        "description": f"{topic} ke baare mein Roman Urdu explainer. Factual claims ko mo'tabar sources se verify karein.",
        "hashtags": ["#RomanUrdu", "#UrduFacts", "#Explainer", "#Shorts"],
        "narration": narration, "scenes": scenes,
    }


def save(script, path):
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
