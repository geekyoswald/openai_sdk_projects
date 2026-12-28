"""Cuts the best takes from the raw recording, times the animation to them and builds the final reels."""
import json, subprocess, sys

RAW = "20261228_191838.mp4"
W = "out/work/"
FPS = 30

# The best takes, in order: (take start, take end, [captions]). A caption is (offset in the take, German, English).
TAKES = [
 (22.61, 26.39, [(0, "Was wäre, wenn ein ganzes Vertriebsteam in einem Chat steckt?", "What if a whole sales team lived in one chat?")]),
 (70.00, 73.35, [(0, "Dafür gibt es hier meinen Multi-Agenten-RAG-Vertriebsassistenten.", "That is my multi-agent RAG sales assistant.")]),
 (115.58, 120.22, [(0, "Er startet ohne jedes Wissen, und er erfindet nichts.", "It starts with zero knowledge, and it never makes things up.")]),
 (152.60, 156.57, [(0, "Deswegen lege ich jetzt die Dokumente in Google Drive ab,", "So I add the documents to Google Drive,")]),
 (176.28, 180.63, [(0, "und jetzt werden sie zerlegt, eingebettet und durchsuchbar.", "and they are split, embedded and searchable.")]),
 (199.89, 202.87, [(0, "Und jetzt, weil meine Dokumente schon bereit sind,", "And now that my documents are ready,")]),
 (203.33, 205.85, [(0, "kann er aus meinen Dokumenten antworten.", "it can answer from my documents.")]),
 (224.85, 227.49, [(0, "Eine Nachricht startet ein Agenten-Team.", "One message starts a team of agents.")]),
 (256.63, 257.62, [(0, "Ein Guardrail prüft,", "A guardrail checks,")]),
 (258.09, 260.66, [(0, "Autoren schreiben, und ein Sales-Manager", "writers draft, and a sales manager")]),
 (261.44, 263.43, [(0, "wählt die besten Entwürfe aus.", "picks the best drafts.")]),
 (299.09, 302.44, [(0, "Dann prüft ein Reviewer-Agent den Entwurf", "Then a reviewer agent checks the draft")]),
 (302.97, 304.56, [(0, "anhand der Dokumente.", "against the documents.")]),
 (324.42, 326.47, [(0, "Ohne mich geht nichts raus.", "Nothing goes out without me.")]),
 (350.54, 355.81, [(0, "Ich verlange Änderungen, gebe frei,", "I ask for changes, I approve,"), (2.55, "und erst dann wird alles gesendet.", "and only then is it sent.")]),
 (375.65, 378.70, [(0, "Neue Preise? Neue Datei rein, und er weiß Bescheid.", "New prices? Add the new file, and it knows.")]),
 (403.91, 407.33, [(0, "Soll er zu viel versprechen, lehnt er höflich ab.", "Ask it to overpromise, and it politely refuses.")]),
 (432.56, 435.55, [(0, "Multi-Agenten, Live-RAG, menschliche Kontrolle.", "Multi-agent, live RAG, human control.")]),
 (439.01, 442.60, [(0, "Anpassbar für jedes Unternehmen. Danke sehr!", "Adaptable to any company. Thank you!")]),
]
# Where each animation scene begins: (take number, seconds into that take)
STARTS = [(0,0), (1,0), (2,0), (3,0), (5,0), (7,0), (11,0), (13,0), (14,2.5), (15,0), (16,0), (17,0)]

BEFORE, AFTER, FADE = 0.14, 0.18, 0.14
# square around head and shoulders in the upright 1080x1920 picture
FACE = "crop=1080:1080:0:520,scale=254:254"

def run(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

frames = lambda s: round(s * FPS) / FPS
inputs, chains, begins, lengths, at = [], [], [], [], 0.0
for k, (a, b, _) in enumerate(TAKES):
    length = frames(b - a + BEFORE + AFTER)
    inputs += ["-ss", f"{a - BEFORE:.3f}", "-t", f"{length:.3f}", "-i", RAW]
    chains.append(f"[{k}:v]{FACE},fps={FPS},tpad=stop_mode=clone:stop_duration=0.1,trim=duration={length:.3f},setpts=PTS-STARTPTS,fps={FPS},settb=AVTB,format=yuv420p[v{k}]")
    chains.append(f"[{k}:a]aresample=48000,apad,atrim=duration={length:.3f},asetpts=PTS-STARTPTS[a{k}]")
    begins.append(at); lengths.append(length)
    at += length - FADE
total = at + FADE

# each take dissolves into the next, so there are no jumps, frozen frames or silences
video, audio = "v0", "a0"
for k in range(1, len(TAKES)):
    chains.append(f"[{video}][v{k}]xfade=transition=fade:duration={FADE}:offset={begins[k]:.3f}[x{k}]")
    chains.append(f"[{audio}][a{k}]acrossfade=d={FADE}[y{k}]")
    video, audio = f"x{k}", f"y{k}"
run(*inputs, "-filter_complex", ";".join(chains), "-map", f"[{video}]", "-map", f"[{audio}]",
    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-ac", "2", "-c:a", "pcm_s16le", W + "face.mkv")

cuts = [begins[k] + (BEFORE + o if o else 0) for k, o in STARTS] + [total]
plan = {"durations": [round(y - x, 4) for x, y in zip(cuts, cuts[1:])], "de": [], "en": []}
caps = [(begins[k] + (BEFORE + o if o else FADE / 2), de, en) for k, (_, _, c) in enumerate(TAKES) for o, de, en in c]
for (start, de, en), end in zip(caps, [c[0] for c in caps[1:]] + [total]):
    plan["de"].append([round(start, 2), round(end, 2), de])
    plan["en"].append([round(start, 2), round(end, 2), en])
open("plan.js", "w").write("window.PLAN = " + json.dumps(plan, ensure_ascii=False) + ";\n")
print("length", round(total, 2), "scenes", [round(d, 1) for d in plan["durations"]], flush=True)

circle = "[1:v]format=yuva420p,geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':a='if(lte(hypot(X-127,Y-127),126),255,0)'[me];[0:v][me]overlay=786:1614[v]"
for lang in (sys.argv[1:] or ["de", "en"]):
    subprocess.run(["node", "render.js", lang], check=True, stderr=subprocess.DEVNULL)
    run("-i", f"out/reel_{lang}.mp4", "-i", W + "face.mkv", "-filter_complex", circle + ";[1:a]loudnorm=I=-15:TP=-1.5[a]",
        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-movflags", "+faststart", "-shortest", f"out/final_{lang}.mp4")
    print(f"out/final_{lang}.mp4", flush=True)
