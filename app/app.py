import os
import time
import socket
import logging

import redis
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Configuration (12-factor: everything that changes between envs comes from env vars)
# ---------------------------------------------------------------------------
# APP_ENV answers "which environment am I?" It sets the app's identity.
# defaults to PROD if the variable is missing.
ENV = os.getenv("APP_ENV", "PROD").upper()
# Debug can only be switched on in DEV: a stray DEBUG=true in PROD is ignored.
DEBUG_MODE = ENV == "DEV" and os.getenv("DEBUG", "false").lower() == "true"

REDIS_HOST = os.getenv("REDIS_HOST", "redis-db")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
COUNTER_KEY = "cafes"

logging.basicConfig(level=logging.DEBUG if DEBUG_MODE else logging.WARNING)
# Werkzeug (the dev server) logs every request at INFO level on its own logger.
# In PROD (verbose OFF) we silence it so only warnings/errors reach the terminal.
if not DEBUG_MODE:
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

# Short timeouts: if Redis is down, fail fast instead of hanging the request.
cache = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)

# Docker 2026 brand palette (docker.com/company/newsroom/media-resources)
BRAND_BASE = "#6172FF"      # Base: primary blue/violet
TRIGGER_RED = "#FF3D40"     # Trigger: DEV accent
FLUX_GREEN = "#00E476"      # Flux: PROD accent


# ---------------------------------------------------------------------------
# Redis helpers (one place for timing + access, used by all routes)
# ---------------------------------------------------------------------------
def timed(operation):
    """Run a Redis operation and return (result, latency in ms)."""
    start = time.perf_counter()
    result = operation()
    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    return result, latency_ms


def read_count():
    """Read the counter WITHOUT changing it. Missing key -> 0."""
    value, latency_ms = timed(lambda: cache.get(COUNTER_KEY))
    return int(value or 0), latency_ms


def increment_count():
    """Add one coffee and return the new total."""
    return timed(lambda: cache.incr(COUNTER_KEY))


def reset_count():
    """Delete the counter: the whale goes back to sleep (count = 0)."""
    _, latency_ms = timed(lambda: cache.delete(COUNTER_KEY))
    return 0, latency_ms


def redis_unavailable(route, err):
    app.logger.error(f"[{route}] Redis indisponible: {err}")
    return jsonify({"error": "Redis indisponible."}), 503


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/api/brew", methods=["POST"])
def brew_coffee():
    try:
        count, latency_ms = increment_count()
    except redis.exceptions.RedisError as err:
        return redis_unavailable("BREW", err)

    app.logger.debug(f"Requête reçue ! POST /api/brew | Total={count} | Latence Redis={latency_ms}ms")
    return jsonify({
        "count": count,
        "latency_ms": latency_ms,
    })


def reset_response(route, log_message):
    """Shared by /api/nap and /api/reboot: reset the counter and answer."""
    try:
        count, latency_ms = reset_count()
    except redis.exceptions.RedisError as err:
        return redis_unavailable(route, err)

    app.logger.debug(f"Requête reçue ! {log_message} | Latence Redis={latency_ms}ms")
    return jsonify({
        "count": count,
        "latency_ms": latency_ms,
    })


@app.route("/api/nap", methods=["POST"])
def take_a_nap():
    return reset_response("NAP", "POST /api/nap | Compteur remis à 0")


@app.route("/api/reboot", methods=["POST"])
def reboot_whale():
    # The "docker system prune + rebuild" is only an animation in the browser:
    # the app cannot (and must not) run Docker commands on the host.
    return reset_response("REBOOT", "POST /api/reboot | Baleine reconstruite, compteur remis à 0")


@app.route("/")
def index():
    container_id = socket.gethostname()
    redis_ok = True
    try:
        count, latency_ms = read_count()
    except redis.exceptions.RedisError as err:
        app.logger.error(f"[GET /] Redis indisponible: {err}")
        redis_ok, count, latency_ms = False, "?", "n/a"

    app.logger.debug(f"Requête reçue ! GET / | Conteneur={container_id} | Compteur={count}")

    is_dev = ENV == "DEV"
    return render_template_string(
        PAGE_TEMPLATE,
        env=ENV,
        is_dev=is_dev,
        base=BRAND_BASE,
        accent=TRIGGER_RED if is_dev else FLUX_GREEN,
        accent_glow="rgba(255, 61, 64, 0.30)" if is_dev else "rgba(0, 228, 118, 0.25)",
        badge_text=("MODE DÉVELOPPEMENT • HOT-RELOAD & DEBUG ACTIFS" if is_dev
                    else "MODE PRODUCTION • CODE FIGÉ & OPTIMISÉ"),
        count=count,
        container_id=container_id,
        latency_ms=latency_ms,
        redis_ok=redis_ok,
    )


# ---------------------------------------------------------------------------
# Template: a constant string rendered by Jinja2 (auto-escaped).
# Never build it with an f-string: values go in as variables, not as code.
# ---------------------------------------------------------------------------
PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Coffee Counter • {{ env }}</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <!-- DM Sans / DM Mono: official Google Fonts fallbacks of Docker's 2026 typefaces -->
    <link href="https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=DM+Sans:wght@400;600;800&family=DM+Serif+Display:ital@0;1&display=swap" rel="stylesheet">
    <style>
        :root {
            /* Docker 2026 palette */
            --ether: #101010;       /* background */
            --ink: #1D1D1D;         /* surfaces */
            --canvas: #F5F2EE;      /* text */
            --zero: #FFFDFA;
            --base: {{ base }};     /* brand blue/violet */
            --air: #D1E4FF;
            --console: #3345D6;
            --sand: #FFCEA5;
            --launch: #FF6A3D;
            --muted: #A39D95;
            --bloom: #F3E5F6;
            --trigger: #FF3D40;
            --card: rgba(255, 253, 250, 0.04);
            --border: rgba(255, 253, 250, 0.10);
            /* environment accent: Trigger (DEV) or Flux (PROD) */
            --accent: {{ accent }};
            --glow: {{ accent_glow }};
        }

        * { box-sizing: border-box; margin: 0; padding: 0; }

        body {
            font-family: 'DM Sans', system-ui, sans-serif;
            background-color: var(--ether);
            color: var(--canvas);
            min-height: 100vh;
            overflow-x: clip;   /* clip (not hidden) keeps position: sticky working */
            position: relative;
        }

        code { font-family: 'DM Mono', ui-monospace, monospace; }

        /* Ambient orbs */
        .orb {
            position: fixed;
            border-radius: 50%;
            filter: blur(90px);
            z-index: 0;
            animation: floatOrb 12s ease-in-out infinite alternate;
        }
        .orb-1 { width: 420px; height: 420px; background: var(--glow); top: -80px; left: -100px; }
        .orb-2 { width: 380px; height: 380px; background: rgba(97, 114, 255, 0.22); bottom: -60px; right: -80px; animation-delay: -5s; }

        @keyframes floatOrb {
            0% { transform: translate(0, 0) scale(1); }
            100% { transform: translate(40px, 30px) scale(1.12); }
        }

        .reveal {
            opacity: 0;
            transform: translateY(24px);
            animation: fadeUp 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }
        @keyframes fadeUp { to { opacity: 1; transform: translateY(0); } }

        .container {
            position: relative;
            z-index: 1;
            width: 92%;
            max-width: 780px;
            margin: 0 auto;
            text-align: center;
        }

        /* ---------------------------------------------------------------
           Layout: hero (title, subtitle, claim + requirements.txt), then the whale stage.
           Without scroll-driven animation support, this is a normal page.
           --------------------------------------------------------------- */
        .hero-sticky {
            position: relative;   /* positioning context for the spotlight (sticky overrides it below) */
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            padding: 40px 0 24px;
        }
        .stage-section { padding: 24px 0 64px; }
        .scroll-hint { display: none; }

        /* ---------------------------------------------------------------
           Scroll-driven animations (pure CSS, no JavaScript library).
           Only if the browser supports them AND the user hasn't asked
           their system to reduce motion.
           --------------------------------------------------------------- */
        @supports (animation-timeline: view()) {
            @media (prefers-reduced-motion: no-preference) {
                /* The hero is taller than the screen; its content sticks while
                   we scroll through it. --hero measures that scroll. */
                .hero {
                    height: 200vh;
                    view-timeline-name: --hero;
                }
                .hero-sticky {
                    position: sticky;
                    top: 0;
                    height: 100vh;
                    min-height: 0;
                    padding: 0;
                }

                /* Sequence over the hero scroll (contain 0% -> 100%):
                     3-14%  subtitle fades up and blurs away
                    12-26%  the title slowly gives way to the claim, in the same place
                    18-30%  requirements.txt rises in where the subtitle was
                    12-30%  the whole block settles up (the file is taller than the subtitle)
                    30-40%  the other lines dim, the joke line lights up
                    38-46%  badge and claim fade away, the spotlight dims
                    42-58%  the file zooms toward you, then holds at full size
                    66-74%  only now does the joke comment appear
                    78-84%  the file blurs out
                    88-100% the title comes back at its home position (more transparent)
                            AND the whale card rises over its lower half, on the same timeline */
                .hero { height: 500vh; }
                /* Share the --hero timeline with the whale card (outside .hero) */
                .container { timeline-scope: --hero; }
                .hero-stack, .title-stack { display: grid; }
                .hero-stack > * { grid-area: 1 / 1; align-self: start; }
                .title-stack > * { grid-area: 1 / 1; align-self: center; }

                /* 0. Title + subtitle start centered, then settle up as the file arrives
                   (the space for the file is already reserved below them) */
                .hero-content {
                    animation: settle linear both, settleBack linear forwards;
                    animation-timeline: --hero, --hero;
                    animation-range: contain 12% contain 30%, contain 88% contain 100%;
                }

                /* 1. Subtitle leaves slowly */
                .hero-sub {
                    animation: subOut linear both;
                    animation-timeline: --hero;
                    animation-range: contain 3% contain 14%;
                }

                /* 2. Title out, claim in (same place); the title comes back at the end.
                      titleBack only fills "forwards" so it can't hide the title before 80%. */
                .title-main {
                    animation: titleOut linear both, titleBack linear forwards;
                    animation-timeline: --hero, --hero;
                    animation-range: contain 12% contain 26%, contain 88% contain 100%;
                }
                .claim-wrap {
                    animation: claimIn linear both, claimOut linear forwards;
                    animation-timeline: --hero, --hero;
                    animation-range: contain 14% contain 28%, contain 38% contain 46%;
                }

                /* 3. The file arrives where the subtitle was */
                .hero-claim {
                    animation: claimIn linear both;
                    animation-timeline: --hero;
                    animation-range: contain 18% contain 30%;
                }

                /* 4. The joke line lights up while the other lines dim */
                .req-file .line:not(.joke) {
                    animation: dimLine linear both;
                    animation-timeline: --hero;
                    animation-range: contain 30% contain 38%;
                }
                .req-file .req-body { overflow: visible; }  /* no scrollbar while the line grows */
                .req-file .line.joke {
                    transform-origin: 0 50%;
                    animation: jokeGlow linear both;
                    animation-timeline: --hero;
                    animation-range: contain 30% contain 40%;
                }

                /* 5. Badge leaves; the light goes down */
                .pill-wrap {
                    animation: heroTextOut linear both;
                    animation-timeline: --hero;
                    animation-range: contain 38% contain 46%;
                }
                .spotlight {
                    animation: spotDim linear both;
                    animation-timeline: --hero;
                    animation-range: contain 38% contain 56%;
                }

                /* 6. The file zooms toward you, holds at full size, then blurs out.
                      Its maximum size depends on the screen width (see --zoom). */
                .req-zoom {
                    animation: reqZoom linear both;
                    animation-timeline: --hero;
                    animation-range: contain 42% contain 84%;
                }

                /* 7. The punchline comment only appears at the very end, at full size */
                .req-body .joke .comment {
                    animation: commentIn linear both;
                    animation-timeline: --hero;
                    animation-range: contain 66% contain 74%;
                }

                /* 8. "Scroll" hint at the bottom of the first screen */
                .scroll-hint {
                    display: block;
                    position: absolute;
                    bottom: 28px;
                    left: 50%;
                    translate: -50% 0;
                    font-family: 'DM Mono', monospace;
                    font-size: 0.8rem;
                    color: var(--muted);
                    animation: hintOut linear both;
                    animation-timeline: --hero;
                    animation-range: contain 0% contain 6%;
                }
                .scroll-hint span { display: inline-block; animation: nudge 1.6s ease-in-out infinite; }

                /* 9. The whale card and telemetry rise into place as they enter */
                .rise-in {
                    animation: riseIn linear both;
                    animation-timeline: view();
                    animation-range: entry 0% cover 30%;
                }
                /* The telemetry line sits at the very bottom of the page: finish its
                   animation as soon as it is fully on screen, or it would stay blurred */
                .telemetry.rise-in { animation-range: entry 0% entry 100%; }

                /* The whale card comes up OVER the returning title: the stage overlaps
                   the end of the hero far enough to cover the title's lower part,
                   and is drawn on top of it (the title shows through the frosted glass) */
                .stage-section {
                    padding-top: 0;
                    /* the hero content is centered (50vh), the title sits ~80px above that
                       center: land the card's top edge just under the title's middle */
                    margin-top: calc(-34vh - 70px);   /* -50vh + 16vh (title back at home position) */
                    position: relative;
                    z-index: 2;
                }
                @media (max-width: 560px) {
                    .stage-section { margin-top: calc(-34vh - 45px); }  /* smaller title on phones */
                }
                /* Same scroll range as the title's return, so both appear together */
                .glass-card.rise-in {
                    animation-timeline: --hero;
                    animation-range: contain 88% contain 100%;
                }
            }
        }

        @keyframes heroTextOut {
            to { opacity: 0; transform: translateY(-70px) scale(0.96); filter: blur(8px); }
        }
        @keyframes settle { from { transform: translateY(16vh); } to { transform: none; } }
        /* end of the intro: back to the home position, so the title returns exactly where it started */
        @keyframes settleBack { from { transform: none; } to { transform: translateY(16vh); } }
        @keyframes subOut {
            to { opacity: 0; transform: translateY(-50px); filter: blur(8px); }
        }
        @keyframes claimIn {
            from { opacity: 0; transform: translateY(70px) scale(0.96); filter: blur(8px); }
            to   { opacity: 1; transform: none; filter: none; }
        }
        @keyframes commentIn {
            from { opacity: 0; transform: translateX(-10px); filter: blur(4px); }
            to   { opacity: 1; transform: none; filter: none; }
        }
        @keyframes dimLine { to { opacity: 0.25; } }
        @keyframes jokeGlow {
            to {
                transform: translateX(6px);
                background: rgba(97, 114, 255, 0.22);
                box-shadow: inset 3px 0 0 var(--base);
            }
        }
        /* range 42% -> 84%: grow until 38% (= 58%), hold until 86% (= 78%), then out */
        @keyframes reqZoom {
            0%   { transform: translateY(0) scale(1); opacity: 1; filter: blur(0); }
            38%  { transform: translateY(-12vh) scale(var(--zoom)); opacity: 1; filter: blur(0); }
            86%  { transform: translateY(-12vh) scale(var(--zoom)); opacity: 1; filter: blur(0); }
            100% { transform: translateY(-14vh) scale(calc(var(--zoom) * 1.12)); opacity: 0; filter: blur(14px); }
        }
        @keyframes titleOut { to { opacity: 0; transform: scale(0.94); filter: blur(10px); } }
        @keyframes titleBack {
            from { opacity: 0; transform: scale(0.94); filter: blur(10px); }
            to   { opacity: 0.32; transform: none; filter: none; }
        }
        @keyframes claimOut { to { opacity: 0; transform: translateY(-40px) scale(0.96); filter: blur(8px); } }
        @keyframes spotDim { to { opacity: 0.2; transform: scale(1.2); } }
        @keyframes titleIn {
            from { opacity: 0; letter-spacing: 0.3em; filter: blur(18px) drop-shadow(0 8px 40px var(--glow)); }
            to   { opacity: 1; letter-spacing: -0.015em; filter: blur(0) drop-shadow(0 8px 40px var(--glow)); }
        }
        @keyframes hintOut { to { opacity: 0; transform: translateY(12px); } }
        @keyframes nudge { 50% { transform: translateY(5px); } }
        @keyframes riseIn {
            from { opacity: 0; transform: translateY(120px) scale(0.92); filter: blur(8px); }
            to   { opacity: 1; transform: none; filter: none; }
        }

        /* Environment pill */
        .env-pill {
            display: inline-flex;
            align-items: center;
            gap: 10px;
            padding: 8px 18px;
            border-radius: 999px;
            background: var(--card);
            border: 1px solid var(--accent);
            font-family: 'DM Mono', monospace;
            font-size: 0.78rem;
            letter-spacing: 0.08em;
            color: var(--accent);
            margin-bottom: 28px;
            box-shadow: 0 0 25px var(--glow);
        }
        .pulse-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--accent); animation: pulse 1.6s infinite; }
        @keyframes pulse {
            0% { box-shadow: 0 0 0 0 var(--glow); }
            70% { box-shadow: 0 0 0 10px rgba(0,0,0,0); }
            100% { box-shadow: 0 0 0 0 rgba(0,0,0,0); }
        }

        /* Zoom factor of requirements.txt: the card (max 520px) reaches ~90% of the screen */
        .req-zoom { --zoom: 2.2; }
        @media (max-width: 1299px) { .req-zoom { --zoom: 1.85; } }
        @media (max-width: 1099px) { .req-zoom { --zoom: 1.5; } }
        @media (max-width: 899px)  { .req-zoom { --zoom: 1.2; } }
        @media (max-width: 699px)  { .req-zoom { --zoom: 1; } }

        /* Cinematic ambience: spotlight behind the title, vignette and film grain */
        .spotlight {
            position: absolute;
            inset: -10% -30%;
            z-index: -1;
            pointer-events: none;
            background:
                radial-gradient(ellipse 38% 30% at 50% 36%, var(--glow), transparent 70%),
                radial-gradient(ellipse 22% 60% at 50% 0%, rgba(255, 206, 165, 0.10), transparent 75%);
        }
        .vignette, .grain {
            position: fixed;
            inset: 0;
            pointer-events: none;
            z-index: 0;   /* behind the content (.container is z-index 1): mood without hiding text */
        }
        .vignette { background: radial-gradient(ellipse at 50% 45%, transparent 45%, rgba(0, 0, 0, 0.78) 100%); }
        .grain {
            opacity: 0.07;
            mix-blend-mode: overlay;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
        }

        /* App name: huge display font, coffee tones into the brand color */
        .app-title {
            font-family: 'DM Serif Display', Georgia, serif;
            font-weight: 400;
            line-height: 0.95;
            padding: 0 0.08em 0.08em;   /* room for the italic overhang inside the gradient */
            background: linear-gradient(100deg, var(--sand) 0%, var(--launch) 45%, var(--base) 100%);
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
        }
        .app-title {
            display: inline-block;
            font-size: clamp(3rem, 11vw, 7rem);
            white-space: nowrap;
            letter-spacing: -0.015em;
            margin-bottom: 22px;
            animation: titleIn 1.8s cubic-bezier(0.16, 1, 0.3, 1) 0.1s both;
        }
        .app-title .cup {
            display: inline-block;
            margin-right: 0.12em;
            -webkit-text-fill-color: initial;
            color: var(--zero);
            font-size: 0.8em;
            vertical-align: 0.06em;
        }
        .claim {
            font-family: 'DM Serif Display', Georgia, serif;
            font-size: clamp(2.2rem, 6vw, 4.2rem);
            font-weight: 400;
            letter-spacing: -0.01em;
            line-height: 1.08;
            margin-bottom: 22px;
            color: var(--zero);
            text-shadow: 0 0 40px var(--glow);
        }

        /* Fake requirements.txt: the joke hides in the last line */
        .req-file {
            max-width: 520px;
            margin: 0 auto 18px auto;
            text-align: left;
            background: var(--ink);
            border: 1px solid var(--border);
            border-radius: 14px;
            overflow: hidden;
            box-shadow: 0 20px 40px -18px rgba(0, 0, 0, 0.7);
        }
        .req-head {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 10px 14px;
            font-family: 'DM Mono', monospace;
            font-size: 0.78rem;
            color: var(--muted);
            border-bottom: 1px solid var(--border);
            background: rgba(255, 253, 250, 0.03);
        }
        .req-head .dot { width: 10px; height: 10px; border-radius: 50%; background: rgba(255, 253, 250, 0.15); }
        .req-body {
            margin: 0;
            padding: 14px 0;
            font-family: 'DM Mono', monospace;
            font-size: clamp(0.85rem, 2.2vw, 1.02rem);
            line-height: 1.75;
            color: var(--canvas);
            counter-reset: line;
            overflow-x: auto;
        }
        .req-body .line { display: block; padding: 0 18px 0 0; white-space: pre; }
        .req-body .line::before {
            counter-increment: line;
            content: counter(line);
            display: inline-block;
            width: 2.6em;
            padding-right: 1em;
            text-align: right;
            color: rgba(255, 253, 250, 0.22);
        }
        .req-body .comment { color: var(--muted); }
        .req-body .pkg { color: var(--air); }
        .req-body .op { color: var(--base); }
        .req-body .joke .pkg { color: var(--sand); }
        .req-body .joke .comment {
            display: inline-block;
            background: linear-gradient(100deg, var(--sand) 0%, var(--launch) 45%, var(--base) 100%);
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
        }
        @media (max-width: 480px) {
            /* narrow screens: shorter gap before the comment so the joke fits */
            .req-body .gap { display: none; }
            .req-body .joke .comment { margin-left: 1.5ch; }
            .req-body { font-size: 0.8rem; }
        }

        .subtitle {
            font-family: 'DM Mono', ui-monospace, monospace;
            text-transform: uppercase;
            letter-spacing: 0.2em;
            color: var(--muted);
            font-size: clamp(0.72rem, 1.6vw, 0.86rem);
            max-width: 620px;
            margin: 0 auto 32px auto;
            line-height: 2;
        }

        /* Main card */
        .glass-card {
            background: var(--card);
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
            border: 1px solid var(--border);
            border-radius: 24px;
            padding: 30px 28px 34px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.6);
        }

        /* Stage: whale + speech bubble + cup */
        .stage {
            display: grid;
            grid-template-columns: 1fr auto;
            align-items: end;
            gap: 10px;
            margin-bottom: 18px;
        }
        @media (max-width: 560px) { .stage { grid-template-columns: 1fr; justify-items: center; } }

        .whale-zone { position: relative; }

        .bubble {
            display: inline-block;
            background: var(--zero);
            color: var(--ether);
            font-weight: 600;
            font-size: 0.92rem;
            padding: 10px 16px;
            border-radius: 16px;
            position: relative;
            margin-bottom: 6px;
            max-width: 360px;
            min-height: 2.6em;
            transition: transform 0.2s ease;
        }
        .bubble::after {
            content: "";
            position: absolute;
            bottom: -8px; left: 38%;
            border: 9px solid transparent;
            border-top-color: var(--zero);
            border-bottom: 0;
        }

        #whale {
            width: 100%;
            max-width: 340px;
            height: auto;
            display: block;
            margin: 0 auto;
            transform-origin: 50% 80%;
            transition: filter 0.2s ease;
        }
        #whale.target { filter: drop-shadow(0 0 18px var(--base)); }
        #whale.gulp { animation: gulp 0.45s ease; }
        @keyframes gulp {
            0% { transform: scale(1); }
            35% { transform: scale(1.08, 0.94); }
            70% { transform: scale(0.97, 1.04); }
            100% { transform: scale(1); }
        }

        /* Whale colors (the dead whale turns grey) */
        .whale-zone { --whale-body: var(--base); --whale-belly: var(--air); --whale-fin: var(--console); }
        .whale-zone[data-anim="dead"] { --whale-body: #7A7A86; --whale-belly: #B9B9C2; --whale-fin: #5C5C66; }

        /* Body animation per mood (data-anim on the wrapper, set by JS) */
        .whale-zone[data-anim="sleep"]   #whale-body { animation: breathe 3.6s ease-in-out infinite; }
        .whale-zone[data-anim="breathe"] #whale-body { animation: breathe 2.6s ease-in-out infinite; }
        .whale-zone[data-anim="slump"]   #whale-body { animation: slump 3s ease-in-out infinite; }
        .whale-zone[data-anim="tilt"]    #whale-body { animation: tilt 1.8s ease-in-out infinite; }
        .whale-zone[data-anim="bob"]     #whale-body { animation: bob 1.6s ease-in-out infinite; }
        .whale-zone[data-anim="hop"]     #whale-body { animation: bounce 0.7s ease-in-out infinite; }
        .whale-zone[data-anim="bounce"]  #whale-body { animation: bounce 0.45s ease-in-out infinite; }
        .whale-zone[data-anim="wobble"]  #whale-body { animation: wobble 0.6s ease-in-out infinite; }
        .whale-zone[data-anim="jitter"]  #whale-body { animation: shake 0.22s linear infinite; }
        .whale-zone[data-anim="shake"]   #whale-body { animation: shake 0.12s linear infinite; }
        .whale-zone[data-anim="shake"] .bubble { animation: shake 0.2s linear infinite; }
        .whale-zone[data-anim="fading"]  #whale-body { animation: fading 2.4s ease-in-out infinite; }
        .whale-zone[data-anim="fading"] { --whale-body: #8E94D6; --whale-belly: #C9CFE6; --whale-fin: #6C70A8; }
        .whale-zone[data-anim="dead"]    #whale-body { transform-origin: 50% 50%; animation: deadFloat 4s ease-in-out infinite; }
        .whale-zone[data-anim="dead"] .bubble { background: #B9B9C2; }

        @keyframes fading {
            0%, 100% { transform: translateY(6px) rotate(-3deg); opacity: 0.9; }
            40% { transform: translateY(10px) rotate(-6deg); opacity: 0.55; }
            44% { opacity: 0.95; }
            48% { opacity: 0.5; }
            52% { opacity: 0.9; }
        }
        @keyframes slump { 50% { transform: translateY(4px) scale(1.02, 0.96) rotate(1deg); } }
        @keyframes tilt { 0%, 100% { transform: rotate(-4deg); } 50% { transform: rotate(4deg); } }
        @keyframes wobble { 25% { transform: rotate(-5deg) scale(1.03); } 75% { transform: rotate(5deg) scale(0.98); } }
        @keyframes deadFloat {
            0%, 100% { transform: translateY(22px) rotate(180deg) scale(0.8); }
            50% { transform: translateY(16px) rotate(178deg) scale(0.8); }
        }

        /* Small face extras */
        .twitch { transform-box: fill-box; transform-origin: center; animation: twitch 0.9s steps(1) infinite; }
        @keyframes twitch { 0%, 70% { transform: scaleY(1); } 72% { transform: scaleY(0.3); } 76% { transform: scaleY(1); } 80% { transform: scaleY(0.4); } }
        .pound { transform-box: fill-box; transform-origin: center; animation: pound 0.5s ease-in-out infinite; }
        @keyframes pound { 30% { transform: scale(1.3); } 60% { transform: scale(0.95); } }
        .chatter { animation: chatter 0.1s linear infinite; }
        @keyframes chatter { 50% { transform: translateY(2px); } }
        .tear { animation: tear 1.2s ease-in infinite; }
        @keyframes tear { from { opacity: 1; } to { opacity: 0.2; transform: translateY(6px); } }
        .rain { animation: rain 0.6s linear infinite; }
        @keyframes rain { from { transform: translateY(-4px); opacity: 1; } to { transform: translateY(8px); opacity: 0; } }
        .float-mark, .think-dots, .notes, .sparkle, .bulb { animation: floatMark 1.8s ease-in-out infinite; }
        @keyframes floatMark { 50% { transform: translateY(-5px); } }
        .sigh { animation: sigh 2.5s ease-out infinite; }
        @keyframes sigh { from { opacity: 0.9; transform: translateX(0); } to { opacity: 0; transform: translate(-14px, 4px); } }
        .ghost { animation: ghostUp 3.5s ease-in-out infinite; }
        @keyframes ghostUp {
            0% { opacity: 0; transform: translateY(40px); }
            30% { opacity: 1; }
            100% { opacity: 0; transform: translateY(-30px); }
        }
        #whale.respawn { animation: respawn 0.7s cubic-bezier(0.34, 1.56, 0.64, 1); }
        @keyframes respawn { from { transform: scale(0.2); opacity: 0; } to { transform: scale(1); opacity: 1; } }

        /* Fake terminal shown during the reboot */
        .terminal {
            position: absolute;
            inset: 48px 0 0 0;
            z-index: 6;
            background: rgba(16, 16, 16, 0.94);
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 14px 16px;
            text-align: left;
            font-family: 'DM Mono', monospace;
            font-size: 0.78rem;
            line-height: 1.6;
            overflow: auto;
            box-shadow: 0 20px 40px -12px rgba(0, 0, 0, 0.7);
        }
        .terminal .t-cmd { color: var(--air); }
        .terminal .t-out { color: var(--muted); }
        .terminal .t-ok { color: #00E476; }
        #whale-body { transform-box: fill-box; transform-origin: 50% 90%; }

        @keyframes breathe { 50% { transform: scale(1.02, 0.98) rotate(-1deg); } }
        @keyframes bob { 50% { transform: translateY(-5px); } }
        @keyframes bounce { 50% { transform: translateY(-10px) scale(1.02, 0.98); } }
        @keyframes shake {
            0% { transform: translate(0, 0) rotate(0); }
            25% { transform: translate(-2px, 1px) rotate(-1deg); }
            50% { transform: translate(2px, -1px) rotate(1deg); }
            75% { transform: translate(-1px, -2px) rotate(0); }
            100% { transform: translate(1px, 2px) rotate(-1deg); }
        }

        .zzz { font-family: 'DM Mono', monospace; font-weight: 500; fill: var(--air); animation: floatZ 2.4s ease-in-out infinite; }
        .zzz.z2 { animation-delay: 0.8s; }
        .zzz.z3 { animation-delay: 1.6s; }
        @keyframes floatZ {
            0% { opacity: 0; transform: translate(0, 6px); }
            40% { opacity: 1; }
            100% { opacity: 0; transform: translate(8px, -14px); }
        }
        .spout { animation: spray 1s ease-in-out infinite; transform-box: fill-box; transform-origin: 50% 100%; }
        @keyframes spray { 50% { transform: scaleY(1.15); } }

        /* Coffee cup button (drag it onto the whale, or click it) */
        .cup-zone { display: flex; flex-direction: column; align-items: center; gap: 6px; }
        .cup-btn {
            background: none;
            border: none;
            cursor: grab;
            touch-action: none;
            padding: 6px;
            border-radius: 18px;
            position: relative;
            z-index: 5;
            transition: transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1);
        }
        .cup-btn:hover { transform: translateY(-4px) rotate(-6deg); }
        .cup-btn:focus-visible { outline: 2px solid var(--base); outline-offset: 4px; }
        .cup-btn.dragging { cursor: grabbing; transition: none; }
        .cup-btn.pour { animation: pour 0.5s ease; }
        .cup-btn:disabled { opacity: 0.4; cursor: not-allowed; }
        .cup-btn svg { width: 110px; height: auto; display: block; pointer-events: none; }
        @keyframes pour {
            0% { transform: translate(0, 0) rotate(0); }
            45% { transform: translate(-40px, -30px) rotate(-55deg); }
            100% { transform: translate(0, 0) rotate(0); }
        }
        .steam-line { animation: rise 2.2s infinite ease-in-out; }
        .steam-line.s2 { animation-delay: 0.5s; }
        .steam-line.s3 { animation-delay: 1s; }
        @keyframes rise {
            0% { opacity: 0; transform: translateY(6px); }
            50% { opacity: 0.85; }
            100% { opacity: 0; transform: translateY(-10px); }
        }
        .cup-hint { font-size: 0.78rem; color: var(--muted); max-width: 150px; line-height: 1.35; }

        /* Animated arrow: "drag me toward the whale" (left on wide screens, up when stacked) */
        .cup-zone { position: relative; }
        .drag-arrow {
            position: absolute;
            right: 100%;
            top: 42px;
            width: 54px;
            color: var(--sand);
            pointer-events: none;
            filter: drop-shadow(0 0 8px rgba(255, 206, 165, 0.45));
            transition: opacity 0.2s ease;
        }
        .drag-arrow svg { display: block; width: 100%; height: auto; animation: dragNudge 1.4s ease-in-out infinite; }
        @keyframes dragNudge {
            0%, 100% { transform: translateX(6px); opacity: 0.35; }
            50%      { transform: translateX(-8px); opacity: 1; }
        }
        .cup-btn.dragging ~ .drag-arrow { opacity: 0; }   /* hide while dragging */
        .cup-btn:disabled ~ .drag-arrow { display: none; } /* no hint if no coffee possible */
        @media (max-width: 560px) {
            .drag-arrow { right: auto; left: 50%; top: -30px; translate: -50% 0; rotate: 90deg; width: 34px; }
        }
        @media (prefers-reduced-motion: reduce) {
            .drag-arrow svg { animation: none; }
        }

        /* Caffeine gauge */
        .gauge-row {
            display: flex;
            align-items: center;
            gap: 14px;
            margin: 4px auto 6px;
            max-width: 560px;
        }
        .gauge {
            flex: 1;
            height: 12px;
            border-radius: 999px;
            background: rgba(255, 253, 250, 0.08);
            overflow: hidden;
        }
        .gauge-fill {
            height: 100%;
            width: 0%;
            border-radius: 999px;
            background: linear-gradient(90deg, var(--air), var(--base), var(--launch));
            transition: width 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
        }
        .mood-label { font-family: 'DM Mono', monospace; font-size: 0.8rem; color: var(--air); min-width: 170px; text-align: left; }

        .counter-label {
            text-transform: uppercase;
            font-size: 0.75rem;
            letter-spacing: 0.16em;
            color: var(--muted);
            margin-top: 14px;
        }
        .counter-value {
            font-family: 'DM Mono', monospace;
            font-size: clamp(3rem, 7vw, 4.4rem);
            font-weight: 500;
            color: var(--accent);
            text-shadow: 0 0 35px var(--glow);
            margin: 2px 0 16px 0;
            transition: transform 0.2s cubic-bezier(0.34, 1.56, 0.64, 1);
        }
        .bump { transform: scale(1.16); }


        .nap-btn {
            background: transparent;
            color: var(--air);
            border: 1px solid rgba(209, 228, 255, 0.35);
            padding: 10px 20px;
            font-family: inherit;
            font-size: 0.9rem;
            font-weight: 600;
            border-radius: 12px;
            cursor: pointer;
            transition: all 0.2s ease;
        }
        .nap-btn:hover { background: rgba(97, 114, 255, 0.18); border-color: var(--base); }
        .nap-btn:disabled { opacity: 0.4; cursor: not-allowed; }
        .actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; }
        .reboot-btn.urgent {
            color: var(--zero);
            background: var(--base);
            border-color: var(--base);
            animation: urgent 1.2s ease-in-out infinite;
        }
        @keyframes urgent { 50% { box-shadow: 0 0 0 8px rgba(97, 114, 255, 0.0), 0 0 24px rgba(97, 114, 255, 0.6); } }

        .telemetry {
            margin-top: 56px;
            padding-bottom: 24px;
            font-family: 'DM Mono', monospace;
            font-size: 0.78rem;
            color: var(--muted);
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 10px;
        }

        .error-banner {
            margin-top: 18px;
            color: var(--launch);
            font-family: 'DM Mono', monospace;
            font-size: 0.85rem;
        }

        code {
            color: var(--canvas);
            background: rgba(255, 253, 250, 0.08);
            padding: 2px 6px;
            border-radius: 4px;
        }
    </style>
</head>
<body>
    <div class="orb orb-1"></div>
    <div class="orb orb-2"></div>
    <div class="vignette" aria-hidden="true"></div>
    <div class="grain" aria-hidden="true"></div>

    <main class="container">
      <section class="hero">
        <div class="hero-sticky">
          <div class="spotlight" aria-hidden="true"></div>
          <div class="hero-content">
            <div class="pill-wrap">
              <div class="env-pill reveal">
                  <span class="pulse-dot"></span>
                  {{ badge_text }}
              </div>
            </div>

            <!-- The claim temporarily takes the title's place (same grid cell) -->
            <div class="title-stack">
              <div class="title-main">
                <h1 class="app-title"><span class="cup" aria-hidden="true">☕</span>Coffee Counter</h1>
              </div>
              <div class="claim-wrap">
                <h2 class="claim reveal" style="animation-delay: 0.1s;">Le café n’est pas une addiction.</h2>
              </div>
            </div>

          <div class="hero-stack">
            <div class="hero-sub">
              <p class="subtitle reveal" style="animation-delay: 0.2s;">
                  Mesure de précision moléculaire du nombre d’expressos requis avant de comprendre
                  que docker est la pire des addictions possible.
              </p>
            </div>

            <div class="hero-claim">
              <div class="req-zoom">
              <div class="req-file reveal" style="animation-delay: 0.15s;" aria-label="Fichier requirements.txt">
                <div class="req-head">
                    <span class="dot"></span><span class="dot"></span><span class="dot"></span>
                    <span>requirements.txt</span>
                </div>
                <pre class="req-body"><span class="line comment"># requirements.txt</span><span class="line"><span class="pkg">flask</span><span class="op">==</span>3.0.3</span><span class="line"><span class="pkg">redis</span><span class="op">==</span>5.0.8</span><span class="line joke"><span class="pkg">cafeine</span><span class="op">&gt;=</span>∞<span class="gap">        </span><span class="comment"># juste une dépendance</span></span></pre>
                </div>
              </div>
            </div>
          </div>
          </div>

          <div class="scroll-hint" aria-hidden="true">Défile pour réveiller la baleine <span>↓</span></div>
        </div>
      </section>

      <section class="stage-section">
        <section class="glass-card rise-in">
            <div class="stage">
                <div class="whale-zone" id="whale-zone" data-anim="sleep">
                    <div class="bubble" id="bubble" aria-live="polite">…</div>

                    <!-- Original whale character (not the Docker logo) -->
                    <svg id="whale" viewBox="0 0 300 210" role="img" aria-label="Baleine endormie">
                        <g id="whale-body">
                            <!-- spout (changes with mood) -->
                            <g id="spout"></g>
                            <!-- tail -->
                            <path d="M232 128 C252 118 262 98 262 78 C272 72 284 70 294 72
                                     C288 82 280 90 270 94 C282 100 290 110 292 122
                                     C280 120 268 114 260 106 C254 124 244 138 228 148 Z"
                                  fill="var(--whale-body)"/>
                            <!-- body -->
                            <path d="M30 140 C30 88 80 58 140 58 C200 58 246 92 246 136
                                     C246 176 204 198 140 198 C72 198 30 180 30 140 Z"
                                  fill="var(--whale-body)"/>
                            <!-- belly -->
                            <path d="M46 150 C70 176 112 186 150 184 C190 182 222 170 236 150
                                     C226 186 190 198 140 198 C88 198 54 182 46 150 Z"
                                  fill="var(--whale-belly)"/>
                            <!-- belly stripes -->
                            <path d="M90 182 Q94 172 98 162 M120 188 Q122 176 124 166 M150 188 Q150 176 150 166 M180 184 Q178 174 176 164"
                                  stroke="var(--whale-fin)" stroke-width="2.5" stroke-linecap="round" fill="none" opacity="0.35"/>
                            <!-- fin -->
                            <path d="M150 160 C164 166 178 178 182 192 C166 190 152 180 146 168 Z" fill="var(--whale-fin)"/>
                            <!-- head shine -->
                            <ellipse cx="100" cy="82" rx="26" ry="9" fill="var(--zero)" opacity="0.18" transform="rotate(-18 100 82)"/>
                            <!-- face (changes with mood) -->
                            <g id="face"></g>
                        </g>
                        <!-- ghost (only when dead), outside the flipped body -->
                        <g id="ghost"></g>
                    </svg>
                    <!-- mini terminal shown during the reboot -->
                    <div class="terminal" id="terminal" hidden aria-live="polite"></div>
                </div>

                <div class="cup-zone">
                    <button class="cup-btn" id="cup" type="button"
                            aria-label="Donner un café à la baleine"
                            {% if not redis_ok %}disabled{% endif %}>
                        <svg viewBox="0 0 120 120" aria-hidden="true">
                            <path class="steam-line s1" d="M40 30 Q34 22 40 14 Q46 6 40 0" stroke="var(--air)" stroke-width="4" fill="none" stroke-linecap="round" opacity="0.7"/>
                            <path class="steam-line s2" d="M58 30 Q52 22 58 14 Q64 6 58 0" stroke="var(--air)" stroke-width="4" fill="none" stroke-linecap="round" opacity="0.7"/>
                            <path class="steam-line s3" d="M76 30 Q70 22 76 14 Q82 6 76 0" stroke="var(--air)" stroke-width="4" fill="none" stroke-linecap="round" opacity="0.7"/>
                            <!-- handle -->
                            <path d="M92 52 C112 52 114 84 92 88" stroke="var(--zero)" stroke-width="9" fill="none" stroke-linecap="round"/>
                            <!-- mug -->
                            <path d="M22 40 H96 L90 100 C89 108 82 114 74 114 H44 C36 114 29 108 28 100 Z" fill="var(--zero)"/>
                            <!-- coffee -->
                            <ellipse cx="59" cy="42" rx="37" ry="7" fill="#5A3420"/>
                            <ellipse cx="52" cy="41" rx="12" ry="2.5" fill="#8A5A3C" opacity="0.8"/>
                            <!-- label -->
                            <rect x="38" y="62" width="42" height="26" rx="6" fill="var(--base)"/>
                            <text x="59" y="80" text-anchor="middle" font-family="DM Mono, monospace" font-size="13" font-weight="500" fill="var(--zero)">CAFÉ</text>
                        </svg>
                    </button>
                    <div class="drag-arrow" aria-hidden="true">
                        <svg viewBox="0 0 60 30">
                            <path d="M56 15 H10" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="7 6" fill="none"/>
                            <path d="M17 6 L6 15 L17 24" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
                        </svg>
                    </div>
                    <div class="cup-hint">Glisse la tasse sur la baleine (ou clique dessus)</div>
                </div>
            </div>

            <div class="gauge-row">
                <div class="gauge" aria-hidden="true"><div class="gauge-fill" id="gauge"></div></div>
                <div class="mood-label" id="mood-label">—</div>
            </div>

            <div class="counter-label">Doses injectées dans Redis</div>
            <div class="counter-value" id="counter">{{ count }}</div>

            <div class="actions">
                <button class="nap-btn" id="nap-btn" type="button" {% if not redis_ok %}disabled{% endif %}>
                    😴 Faire une sieste (remettre à 0)
                </button>
                <button class="nap-btn reboot-btn" id="reboot-btn" type="button" {% if not redis_ok %}disabled{% endif %}>
                    ♻️ Reboot (system prune &amp; rebuild)
                </button>
            </div>

            <div class="error-banner" id="error" {% if redis_ok %}hidden{% endif %}>
                ⚠️ Redis est injoignable. Le compteur reviendra quand la base sera de retour.
            </div>
        </section>

        {% if is_dev %}
        <div class="telemetry rise-in">
            <span>🔍 <b>DEBUG TELEMETRY:</b></span>
            <span>Container: <code>{{ container_id }}</code></span>
            <span>•</span>
            <span>Redis Read: <code>{{ latency_ms }} ms</code></span>
            <span>•</span>
            <span>Volume: <code>./app:/code (Live)</code></span>
        </div>
        {% else %}
        <div class="telemetry rise-in">
            <span>🔒 <b>CLUSTER NODE:</b> <code>{{ container_id }}</code></span>
            <span>•</span>
            <span>Build: <code>Immutable Image</code></span>
        </div>
        {% endif %}
      </section>
    </main>

    <script>
        // ==================================================================
        // MOODS — one entry per level. To add a mood, add a line here:
        //   min   = number of coffees where this mood starts
        //   face  = a drawing from FACE (below), spout = one from SPOUT
        //   anim  = body animation (CSS: .whale-zone[data-anim="..."])
        // Order matters: keep "min" increasing.
        // ==================================================================
        const OVERDOSE_AT = 16;
        const DEAD_AT = 18;

        const MOODS = [
            { min: 0,  label: "😴 Dort profondément",  say: "zZz… réveillez-moi quand le build est fini.",          face: "asleep",    spout: "none",     anim: "sleep" },
            { min: 1,  label: "🥱 Somnole",             say: "Mmh… quelqu’un a dit café ?",                         face: "drowsy",    spout: "drop",     anim: "breathe" },
            { min: 2,  label: "😒 Lasse",               say: "Encore un projet, pff... ?",                          face: "weary",     spout: "none",     anim: "slump" },
            { min: 3,  label: "🫩 Convaincue",          say: "Ok ok. Je m'y mets.",                                 face: "resigned",  spout: "drop",     anim: "breathe" },
            { min: 4,  label: "🫪 Réveillée",           say: "Attends, comment on ouvre docker déjà?",              face: "confused",  spout: "small",    anim: "tilt" },
            { min: 5,  label: "😐 Intéressée",          say: "Choisir une image.... ",                              face: "thinking",  spout: "small",    anim: "still" },
            { min: 6,  label: "🙂 Contente",            say: "Le conteneur, c'est bon...",                          face: "content",   spout: "small",    anim: "bob" },
            { min: 7,  label: "😅 En pleine forme",     say: "Ah oui, le docker compose!",                          face: "eureka",    spout: "fountain", anim: "bob" },
            { min: 8,  label: "🤯 Se remet en question", say: "Mais pourquoi ça marche paaaaaaaaaaas.",             face: "crying",    spout: "none",     anim: "slump" },
            { min: 9,  label: "🥲 Soulagée",           say: "Attends… ça marche ?! Personne ne touche à rien.",    face: "relieved",  spout: "small",    anim: "breathe" },
            { min: 10, label: "😄 En pleine forme",    say: "Wii je déploie en prod un vendredi, même pas peur !", face: "joyful",    spout: "fountain", anim: "hop" },
            { min: 11, label: "🤩 Hyperactive",         say: "JEPEUXRÉÉCRIRETOUTLEDOCKERFILEENRUST !!",             face: "hyper",     spout: "big",      anim: "bounce" },
            { min: 12, label: "😵‍💫 Survoltée",            say: "J'ai dockerisé ma cafetière. ET MON FRIGO.",         face: "twitchy",   spout: "big",      anim: "bounce" },
            { min: 13, label: "🤪 Euphorique",          say: "J'ENTENDS les ports réseau. Le 8080 chante faux.",    face: "starry",    spout: "big",      anim: "wobble" },
            { min: 14, label: "💓 Palpitations",        say: "Mon cœur fait du port-forwarding… 8080:5000…",        face: "heart",     spout: "coffee",   anim: "jitter" },
            { min: 15, label: "🥶 Tremblements",        say: "K-k-kubernetes ? P-pourquoi pas k-kubernetes ?!",     face: "shivering", spout: "coffee",   anim: "jitter" },
            { min: OVERDOSE_AT, label: "🌀 Surdose de caféine", say: "Je… vois… les… layers… STOP LE CAFÉ !",      face: "overdose",  spout: "coffee",   anim: "shake" },
            { min: 17, label: "⚠️ Unhealthy",          say: "Healthcheck failed (3/3)… je vois une lumière au bout du tunnel SSH…", face: "fading", spout: "none", anim: "fading" },
            { min: DEAD_AT, label: "💀 Exited (137)",   say: "Container exited with code 137 (OOMKilled). RIP. Il faut un reboot…", face: "dead", spout: "none", anim: "dead", dead: true },
        ];

        // ------------------------------------------------------------------
        // Drawing helpers (whale viewBox 0 0 300 210, eyes at y=118)
        // ------------------------------------------------------------------
        const EYE_L = 92, EYE_R = 140, EYE_Y = 118;
        const INK = 'var(--ether)', WHITE = 'var(--zero)';

        const eye = (x, { r = 11, px = 2, py = 0, pr = 6, shine = true } = {}) =>
            `<circle cx="${x}" cy="${EYE_Y}" r="${r}" fill="${WHITE}"/>
             <circle cx="${x + px}" cy="${EYE_Y + py}" r="${pr}" fill="${INK}"/>` +
            (shine ? `<circle cx="${x + px + 2}" cy="${EYE_Y + py - 3}" r="2" fill="${WHITE}"/>` : '');
        const eyes = (opts) => eye(EYE_L, opts) + eye(EYE_R, opts);

        // heavy eyelid covering the top of an eye (lid = how far it comes down)
        const lid = (x, lid = 0) =>
            `<path d="M${x - 12} ${EYE_Y + lid} H${x + 12} V${EYE_Y - 13} H${x - 12} Z" fill="var(--whale-body)"/>
             <path d="M${x - 11} ${EYE_Y + lid} H${x + 11}" stroke="${INK}" stroke-width="3.5" stroke-linecap="round"/>`;
        const brow = (x, d) => `<path d="${d}" stroke="${INK}" stroke-width="3.5" fill="none" stroke-linecap="round" transform="translate(${x} ${EYE_Y})"/>`;
        const mouth = (d, fill = 'none') => `<path d="${d}" stroke="${INK}" stroke-width="4" fill="${fill}" stroke-linecap="round" stroke-linejoin="round"/>`;
        const blush = (color = 'var(--sand)', o = 0.85) =>
            `<ellipse cx="74" cy="138" rx="10" ry="6" fill="${color}" opacity="${o}"/>
             <ellipse cx="158" cy="138" rx="10" ry="6" fill="${color}" opacity="${o}"/>`;
        const drop = (x, y, s = 1) =>
            `<path d="M${x} ${y} c${-6 * s} ${10 * s} ${-6 * s} ${16 * s} 0 ${18 * s} c${6 * s} ${-2 * s} ${6 * s} ${-8 * s} 0 ${-18 * s} Z" fill="var(--air)"/>`;
        const star = (cx, cy, r, fill = 'var(--sand)') => {
            const pts = [];
            for (let i = 0; i < 10; i++) {
                const a = Math.PI / 5 * i - Math.PI / 2, rr = i % 2 ? r * 0.45 : r;
                pts.push(`${(cx + rr * Math.cos(a)).toFixed(1)},${(cy + rr * Math.sin(a)).toFixed(1)}`);
            }
            return `<polygon points="${pts.join(' ')}" fill="${fill}"/>`;
        };
        const spiral = (x) =>
            `<path d="M${x} ${EYE_Y} m-2 0 a2 2 0 1 1 4 0 a5 5 0 1 1 -9 0 a8 8 0 1 1 15 0 a11 11 0 1 1 -21 0" stroke="${WHITE}" stroke-width="3" fill="none" stroke-linecap="round"/>`;

        const FACE = {
            asleep:
                mouth(`M${EYE_L - 11} ${EYE_Y} Q${EYE_L} ${EYE_Y + 8} ${EYE_L + 11} ${EYE_Y}`) +
                mouth(`M${EYE_R - 11} ${EYE_Y} Q${EYE_R} ${EYE_Y + 8} ${EYE_R + 11} ${EYE_Y}`) +
                `<ellipse cx="116" cy="142" rx="5" ry="6" fill="${INK}"/>
                 <text class="zzz z1" x="150" y="80" font-size="18">z</text>
                 <text class="zzz z2" x="164" y="64" font-size="22">z</text>
                 <text class="zzz z3" x="180" y="46" font-size="28">Z</text>`,

            drowsy:
                eyes({ r: 10, px: 0, py: 3, pr: 5, shine: false }) + lid(EYE_L) + lid(EYE_R) +
                `<ellipse cx="116" cy="145" rx="9" ry="11" fill="${INK}"/>
                 <ellipse cx="116" cy="150" rx="5" ry="4" fill="var(--launch)" opacity="0.8"/>`,

            // half-closed eyes looking down, small frown, a sigh puff
            weary:
                eyes({ r: 10, px: -3, py: 4, pr: 5, shine: false }) + lid(EYE_L, 3) + lid(EYE_R, 3) +
                mouth('M106 147 Q116 141 126 147') +
                `<g class="sigh"><ellipse cx="66" cy="150" rx="8" ry="5" fill="var(--air)" opacity="0.6"/>
                 <ellipse cx="54" cy="156" rx="5" ry="3.5" fill="var(--air)" opacity="0.45"/></g>`,

            // eyes open, determined brows, straight mouth
            resigned:
                eyes({ r: 10, px: 1, pr: 5 }) +
                brow(EYE_L, 'M-12 -17 L10 -13') + brow(EYE_R, 'M12 -17 L-10 -13') +
                mouth('M106 144 H126'),

            // one big eye, one small, raised brow, "o" mouth, question mark
            confused:
                eye(EYE_L, { r: 13, px: 1, py: -3, pr: 6 }) + eye(EYE_R, { r: 9, px: 1, py: -2, pr: 4 }) +
                brow(EYE_L, 'M-12 -22 Q0 -30 12 -22') +
                `<ellipse cx="121" cy="146" rx="4.5" ry="5.5" fill="${INK}"/>
                 <text class="float-mark" x="176" y="86" font-size="36" font-weight="800" fill="var(--sand)" font-family="DM Sans, sans-serif">?</text>`,

            // eyes looking up-right, sideways mouth, thought dots
            thinking:
                eyes({ r: 11, px: 4, py: -4, pr: 6 }) +
                mouth('M106 146 Q118 149 127 141') +
                `<g class="think-dots"><circle cx="166" cy="92" r="3.5" fill="var(--air)"/>
                 <circle cx="178" cy="78" r="5" fill="var(--air)"/>
                 <circle cx="193" cy="62" r="7" fill="var(--air)"/></g>`,

            content:
                eyes() + mouth('M104 142 Q116 150 128 142'),

            // happy face + lightbulb
            eureka:
                eyes({ r: 12, px: 1, py: 1, pr: 8 }) +
                `<circle cx="${EYE_L - 2}" cy="${EYE_Y + 4}" r="1.5" fill="${WHITE}"/><circle cx="${EYE_R - 2}" cy="${EYE_Y + 4}" r="1.5" fill="${WHITE}"/>` +
                blush() +
                `<path d="M100 138 Q116 160 132 138 Z" fill="${INK}"/>
                 <path d="M108 146 Q116 152 124 146" fill="var(--launch)"/>
                 <g class="bulb"><circle cx="190" cy="66" r="12" fill="var(--sand)"/>
                 <rect x="185" y="77" width="10" height="7" rx="2" fill="var(--canvas)"/>
                 <path d="M190 44 V38 M172 52 L167 48 M208 52 L213 48 M168 68 H162 M212 68 H218" stroke="var(--sand)" stroke-width="3" stroke-linecap="round"/></g>`,

            // sad closed eyes, tears, open frown, rain cloud
            crying:
                mouth(`M${EYE_L - 11} ${EYE_Y + 3} Q${EYE_L} ${EYE_Y - 6} ${EYE_L + 11} ${EYE_Y + 3}`) +
                mouth(`M${EYE_R - 11} ${EYE_Y + 3} Q${EYE_R} ${EYE_Y - 6} ${EYE_R + 11} ${EYE_Y + 3}`) +
                `<path class="tear" d="M${EYE_L - 6} ${EYE_Y + 6} Q${EYE_L - 9} ${EYE_Y + 22} ${EYE_L - 6} ${EYE_Y + 34}" stroke="var(--air)" stroke-width="4" fill="none" stroke-linecap="round"/>
                 <path class="tear" d="M${EYE_R + 6} ${EYE_Y + 6} Q${EYE_R + 9} ${EYE_Y + 22} ${EYE_R + 6} ${EYE_Y + 34}" stroke="var(--air)" stroke-width="4" fill="none" stroke-linecap="round"/>
                 <path d="M102 152 Q116 134 130 152 Z" fill="${INK}"/>
                 <g class="cloud"><ellipse cx="128" cy="30" rx="26" ry="13" fill="#6E6E78"/>
                 <ellipse cx="110" cy="34" rx="16" ry="11" fill="#6E6E78"/><ellipse cx="148" cy="35" rx="16" ry="10" fill="#6E6E78"/>
                 <path class="rain" d="M108 48 l-3 8 M124 50 l-3 8 M140 48 l-3 8 M152 50 l-3 8" stroke="var(--air)" stroke-width="2.5" stroke-linecap="round"/></g>`,

            // ^ ^ eyes, big open laugh, blush, sparkles
            joyful:
                mouth(`M${EYE_L - 11} ${EYE_Y + 3} Q${EYE_L} ${EYE_Y - 10} ${EYE_L + 11} ${EYE_Y + 3}`) +
                mouth(`M${EYE_R - 11} ${EYE_Y + 3} Q${EYE_R} ${EYE_Y - 10} ${EYE_R + 11} ${EYE_Y + 3}`) +
                blush() +
                `<path d="M96 136 Q116 170 136 136 Z" fill="${INK}"/>
                 <path d="M106 152 Q116 160 126 152 Q116 146 106 152 Z" fill="var(--launch)"/>
                 <g class="sparkle">${star(60, 92, 9)}${star(186, 86, 11)}${star(172, 56, 6)}</g>`,

            // after the crisis: big surprised eyes, one happy tear, wobbly smile
            relieved:
                eyes({ r: 13, px: 0, py: 0, pr: 6 }) +
                brow(EYE_L, 'M-12 -22 Q0 -30 12 -22') + brow(EYE_R, 'M-12 -22 Q0 -30 12 -22') +
                drop(EYE_R + 14, EYE_Y + 6, 0.8) + blush() +
                mouth('M102 143 Q109 151 116 145 Q123 151 130 143'),

            // nearly gone: eyes rolled up under heavy lids, tongue out, sweat
            fading:
                eyes({ r: 10, px: 0, py: -6, pr: 4, shine: false }) + lid(EYE_L, 2) + lid(EYE_R, 2) +
                mouth('M104 146 Q116 140 128 146') +
                `<path d="M110 146 Q110 162 117 162 Q124 162 124 146 Z" fill="var(--launch)" opacity="0.8"/>` +
                drop(168, 98) + drop(64, 104, 0.7) +
                `<text class="float-mark" x="176" y="70" font-size="13" font-family="DM Mono, monospace" fill="var(--sand)">unhealthy</text>`,

            hyper:
                eyes({ r: 15, px: 0, py: -2, pr: 3.5, shine: false }) +
                brow(EYE_L, 'M-14 -22 Q0 -38 14 -22') + brow(EYE_R, 'M-14 -22 Q0 -38 14 -22') +
                `<path d="M94 138 Q116 168 138 138 Z" fill="${INK}"/>
                 <path d="M98 140 H134 L131 146 H101 Z" fill="${WHITE}"/>
                 <path d="M196 70 L188 86 H198 L190 102" stroke="var(--sand)" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`,

            // one huge eye, one twitching, jagged teeth
            twitchy:
                eye(EYE_L, { r: 16, px: 0, py: 0, pr: 3, shine: false }) +
                `<g class="twitch">${eye(EYE_R, { r: 10, px: 0, py: 1, pr: 3, shine: false })}${lid(EYE_R, -2)}</g>` +
                `<path d="M94 138 H138 L134 152 H98 Z" fill="${WHITE}" stroke="${INK}" stroke-width="3.5" stroke-linejoin="round"/>
                 <path d="M94 145 H138 M105 138 V152 M116 138 V152 M127 138 V152" stroke="${INK}" stroke-width="2.5"/>
                 <path d="M196 66 L188 82 H198 L190 98 M212 80 L206 92 H213 L207 104" stroke="var(--sand)" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`,

            // star eyes, tongue out, music notes
            starry:
                star(EYE_L, EYE_Y, 15) + star(EYE_R, EYE_Y, 15) + blush('var(--bloom)', 0.9) +
                `<path d="M96 136 Q116 166 136 136 Z" fill="${INK}"/>
                 <path d="M108 148 Q108 168 117 168 Q126 168 126 148 Z" fill="var(--launch)"/>
                 <g class="notes" fill="var(--air)" font-family="DM Sans, sans-serif" font-weight="800">
                 <text x="172" y="78" font-size="26">♪</text><text x="194" y="56" font-size="22">♫</text><text x="40" y="90" font-size="20">♪</text></g>`,

            // wide eyes, worried mouth, sweat, pounding heart on the body
            heart:
                eyes({ r: 14, px: 0, py: 0, pr: 4, shine: false }) +
                brow(EYE_L, 'M-12 -20 L12 -26') + brow(EYE_R, 'M12 -20 L-12 -26') +
                `<ellipse cx="116" cy="147" rx="7" ry="8" fill="${INK}"/>` +
                drop(172, 92) +
                `<path class="pound" d="M196 150 C196 140 210 138 212 148 C214 138 228 140 228 150 C228 162 212 170 212 174 C212 170 196 162 196 150 Z" fill="var(--trigger)"/>`,

            // vibrating eyes (doubled), chattering teeth, sweat drops
            shivering:
                `<g opacity="0.35" transform="translate(-3 0)">${eyes({ r: 12, px: 0, pr: 3, shine: false })}</g>` +
                `<g opacity="0.35" transform="translate(3 0)">${eyes({ r: 12, px: 0, pr: 3, shine: false })}</g>` +
                eyes({ r: 12, px: 0, pr: 3, shine: false }) +
                `<g class="chatter"><rect x="98" y="138" width="36" height="14" rx="3" fill="${WHITE}" stroke="${INK}" stroke-width="3"/>
                 <path d="M98 145 H134 M107 138 V152 M116 138 V152 M125 138 V152" stroke="${INK}" stroke-width="2"/></g>` +
                drop(168, 94) + drop(62, 100, 0.8),

            overdose:
                spiral(EYE_L) + spiral(EYE_R) +
                mouth('M96 146 L102 140 L108 146 L114 140 L120 146 L126 140 L132 146 L138 140') +
                drop(170, 96) + drop(60, 100, 0.8) + blush('var(--launch)', 0.7),

            // X eyes, tongue out (the body is flipped belly-up by CSS)
            dead:
                mouth(`M${EYE_L - 8} ${EYE_Y - 8} L${EYE_L + 8} ${EYE_Y + 8} M${EYE_L + 8} ${EYE_Y - 8} L${EYE_L - 8} ${EYE_Y + 8}`) +
                mouth(`M${EYE_R - 8} ${EYE_Y - 8} L${EYE_R + 8} ${EYE_Y + 8} M${EYE_R + 8} ${EYE_Y - 8} L${EYE_R - 8} ${EYE_Y + 8}`) +
                mouth('M104 144 H128') +
                `<path d="M114 144 Q114 160 121 160 Q128 160 128 144 Z" fill="var(--launch)" opacity="0.85"/>`,
        };

        // Water spout above the blowhole (x≈140, y≈58)
        const SPOUT = {
            none: ``,
            drop: `<circle cx="140" cy="48" r="4" fill="var(--air)" opacity="0.7"/>`,
            small: `<path class="spout" d="M140 58 C138 46 136 38 140 30 C144 38 142 46 140 58 Z" fill="var(--air)"/>`,
            fountain: `<g class="spout"><path d="M140 58 C136 44 132 34 122 28 M140 58 C140 42 140 32 140 22 M140 58 C144 44 148 34 158 28" stroke="var(--air)" stroke-width="5" fill="none" stroke-linecap="round"/></g>`,
            big: `<g class="spout"><path d="M140 58 C132 40 120 28 104 22 M140 58 C138 36 140 20 140 6 M140 58 C148 40 160 28 176 22" stroke="var(--air)" stroke-width="6" fill="none" stroke-linecap="round"/>
                  <circle cx="100" cy="20" r="5" fill="var(--air)"/><circle cx="180" cy="20" r="5" fill="var(--air)"/><circle cx="140" cy="4" r="5" fill="var(--air)"/></g>`,
            coffee: `<g class="spout"><path d="M140 58 C120 50 130 30 112 22 M140 58 C160 46 146 30 168 18 M140 58 C134 40 150 30 140 10" stroke="#8A5A3C" stroke-width="6" fill="none" stroke-linecap="round"/>
                  <circle cx="108" cy="18" r="5" fill="#8A5A3C"/><circle cx="172" cy="14" r="5" fill="#8A5A3C"/></g>`,
        };

        // Ghost that floats up when the whale is dead (outside the flipped body)
        const GHOST = `
            <g class="ghost"><g transform="translate(0 -22)">
              <ellipse cx="150" cy="30" rx="22" ry="5" fill="none" stroke="var(--sand)" stroke-width="3"/>
              <path d="M118 82 C118 56 134 42 150 42 C168 42 182 56 182 80 L182 104 L174 96 L166 104 L158 96 L150 104 L142 96 L134 104 L126 96 L118 104 Z"
                    fill="var(--zero)" opacity="0.85"/>
              <circle cx="140" cy="70" r="4" fill="var(--ether)"/><circle cx="160" cy="70" r="4" fill="var(--ether)"/>
              <ellipse cx="150" cy="84" rx="5" ry="4" fill="var(--ether)"/>
            </g></g>`;

        const zone = document.getElementById('whale-zone');
        const whale = document.getElementById('whale');
        const face = document.getElementById('face');
        const spout = document.getElementById('spout');
        const ghost = document.getElementById('ghost');
        const bubble = document.getElementById('bubble');
        const gauge = document.getElementById('gauge');
        const moodLabel = document.getElementById('mood-label');
        const counterEl = document.getElementById('counter');
        const errorEl = document.getElementById('error');
        const cup = document.getElementById('cup');
        const napBtn = document.getElementById('nap-btn');
        const rebootBtn = document.getElementById('reboot-btn');
        const terminal = document.getElementById('terminal');
        const redisOk = errorEl.hidden;
        let busy = false;
        let isDead = false;

        function moodIndex(count) {
            let index = 0;
            MOODS.forEach((mood, i) => { if (count >= mood.min) index = i; });
            return index;
        }

        // Enable/disable the controls depending on state
        function setControls() {
            const off = busy || !redisOk;
            cup.disabled = off || isDead;       // no coffee for a dead whale
            napBtn.disabled = off || isDead;    // no nap either: she needs a reboot
            rebootBtn.disabled = off;
            rebootBtn.classList.toggle('urgent', isDead && !busy);
        }

        function renderWhale(count) {
            const n = Number(count);
            if (Number.isNaN(n)) {
                // Redis down: she sleeps, and says why
                showMood(0, "Redis est injoignable… je retourne dormir.");
                gauge.style.width = '0%';
                return;
            }
            showMood(moodIndex(n));
            gauge.style.width = Math.min(n / DEAD_AT, 1) * 100 + '%';
        }

        function showMood(i, sayOverride) {
            const mood = MOODS[i];
            isDead = !!mood.dead;
            zone.dataset.anim = mood.anim;
            face.innerHTML = FACE[mood.face] || '';
            spout.innerHTML = SPOUT[mood.spout] || '';
            ghost.innerHTML = isDead ? GHOST : '';
            moodLabel.textContent = mood.label;
            bubble.textContent = sayOverride || mood.say;
            whale.setAttribute('aria-label', 'Baleine : ' + mood.label);
            setControls();
        }

        function updateFromServer(data) {
            counterEl.textContent = data.count;
            counterEl.classList.add('bump');
            setTimeout(() => counterEl.classList.remove('bump'), 200);
            renderWhale(data.count);
        }

        async function callApi(path) {
            const res = await fetch(path, { method: 'POST' });
            if (!res.ok) {
                throw new Error(`HTTP ${res.status}`);
            }
            return res.json();
        }

        async function run(path, before) {
            if (busy) return;
            busy = true;
            setControls();
            try {
                if (before) await before();
                const data = await callApi(path);
                errorEl.hidden = true;
                updateFromServer(data);
                return data;
            } catch (err) {
                console.error("Erreur Redis:", err);
                errorEl.hidden = false;
            } finally {
                busy = false;
                setControls();
            }
        }

        function giveCoffee() {
            if (busy || cup.disabled) return;
            cup.classList.remove('pour');
            void cup.offsetWidth;            // restart the CSS animation
            cup.classList.add('pour');
            whale.classList.remove('gulp');
            void whale.offsetWidth;
            whale.classList.add('gulp');
            run('/api/brew');
        }

        // ------------------------------------------------------------------
        // Reboot: fake "docker system prune + rebuild" in a mini terminal,
        // then the server resets the counter and the whale respawns asleep.
        // ------------------------------------------------------------------
        const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

        async function playRebootLog() {
            const lines = [
                ['cmd', '$ docker compose down'],
                ['out', ' ✔ Container baleine   Removed'],
                ['cmd', '$ docker system prune -af'],
                ['out', 'Deleted Images: baleine:cafeinee'],
                ['out', 'Total reclaimed space: 4.2GB (de café)'],
                ['cmd', '$ docker compose up --build -d'],
                ['out', ' => [baleine 1/3] FROM ocean:latest'],
                ['out', ' => [baleine 2/3] RUN pip install sommeil'],
                ['out', ' => [baleine 3/3] COPY ./reves /code'],
                ['ok',  ' ✔ Container baleine   Started'],
            ];
            terminal.innerHTML = '';
            terminal.hidden = false;
            for (const [kind, text] of lines) {
                const row = document.createElement('div');
                row.className = 't-' + kind;
                row.textContent = text;
                terminal.appendChild(row);
                terminal.scrollTop = terminal.scrollHeight;
                await sleep(kind === 'cmd' ? 520 : 260);
            }
            await sleep(500);
        }

        async function reboot() {
            await run('/api/reboot', playRebootLog);
            terminal.hidden = true;
            whale.classList.remove('respawn');
            void whale.offsetWidth;
            whale.classList.add('respawn');
        }

        // ------------------------------------------------------------------
        // Drag the cup onto the whale (pointer events: mouse + touch)
        // A simple click (no movement) also gives a coffee.
        // ------------------------------------------------------------------
        let drag = null;

        function isOverWhale(event) {
            const r = whale.getBoundingClientRect();
            return event.clientX >= r.left && event.clientX <= r.right &&
                   event.clientY >= r.top && event.clientY <= r.bottom;
        }

        cup.addEventListener('pointerdown', (event) => {
            if (cup.disabled || busy) return;
            drag = { x: event.clientX, y: event.clientY, moved: false };
            cup.setPointerCapture(event.pointerId);
            cup.classList.add('dragging');
        });

        cup.addEventListener('pointermove', (event) => {
            if (!drag) return;
            const dx = event.clientX - drag.x;
            const dy = event.clientY - drag.y;
            if (Math.hypot(dx, dy) > 6) drag.moved = true;
            cup.style.transform = `translate(${dx}px, ${dy}px) rotate(${Math.max(-60, dx / 4)}deg)`;
            whale.classList.toggle('target', isOverWhale(event));
        });

        function endDrag(event, cancelled) {
            if (!drag) return;
            const wasMoved = drag.moved;
            const hit = !cancelled && isOverWhale(event);
            drag = null;
            cup.classList.remove('dragging');
            cup.style.transform = '';
            whale.classList.remove('target');
            if (!cancelled && (!wasMoved || hit)) giveCoffee();
        }
        cup.addEventListener('pointerup', (event) => endDrag(event, false));
        cup.addEventListener('pointercancel', (event) => endDrag(event, true));

        // Keyboard users: Enter / Space trigger a "click" with detail === 0
        cup.addEventListener('click', (event) => { if (event.detail === 0) giveCoffee(); });

        napBtn.addEventListener('click', () => run('/api/nap'));
        rebootBtn.addEventListener('click', reboot);

        // Initial state from the server-rendered counter
        renderWhale(counterEl.textContent.trim());
    </script>
</body>
</html>
"""


if __name__ == "__main__":
    # The Dockerfile starts the app with `python app.py`, so this block runs in
    # both DEV and PROD. debug=True (DEV only) enables the auto-reloader that the
    # ./app:/code volume relies on. Werkzeug is a development server: for a real
    # production deployment, switch the Dockerfile CMD to a WSGI server, e.g.:
    #   gunicorn --bind 0.0.0.0:5000 app:app
    app.run(host="0.0.0.0", port=5000, debug=DEBUG_MODE)
