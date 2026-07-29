#!/home/jack/Desktop/Kokoro-TTS-Pause/venv/bin/python
import os
import json
import time
import threading
import requests
import base64
from io import BytesIO
from datetime import datetime
from PIL import Image
from flask import Flask, render_template_string, jsonify, request, url_for
from icecream import ic

app = Flask(__name__)
app.secret_key = 'tarot_autopilot_secret_key_13579'

# Configuration
OUTPUT_FOLDER = 'static/tarot_images'
JSON_DB = os.path.join(OUTPUT_FOLDER, 'generations.json')

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Autopilot Controller Class
class TarotAutopilot:
    def __init__(self, db_path, output_dir):
        self.db_path = db_path
        self.output_dir = output_dir
        self.status = "idle"  # "idle", "generating", "paused", "stopped", "completed"
        self.current_index = 0
        self.total_count = 0
        self.prompts = []
        
        self.active_style = ""
        self.active_card = ""
        self.active_prompt = ""
        self.active_seed = 12345
        
        self.use_api_server = True
        self.api_url = "http://127.0.0.1:5000/api/generate"
        self.steps = 4
        self.cfg = 1.10
        self.model = ""
        
        self.thread = None
        self.lock = threading.Lock()
        
        self.build_prompts_list()
        self.db = self.load_db()
        self.current_index = len(self.db.get("runs", []))

    def load_db(self):
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, "r") as f:
                    return json.load(f)
            except Exception as e:
                ic("Error loading database, resetting", e)
        return {"runs": []}

    def save_db(self):
        try:
            with open(self.db_path, "w") as f:
                json.dump(self.db, f, indent=2)
        except Exception as e:
            ic("Error saving database", e)

    def build_prompts_list(self):
        styles = [
            "Gothic", "Watercolor", "Steampunk", "Cyberpunk", "Vintage", 
            "Fantasy", "Minimalist", "Surrealist", "Abstract", "Pop Art",
            "Renaissance", "Anime", "Impressionist", "Retro style", "Victorian", 
            "Futuristic", "Celtic", "Comic Book", "Bohemian", "Medieval", 
            "Psychedelic", "Tribal", "Baroque", "Contemporary"
        ]
        
        self.prompts = []
        for style in styles:
            cards = [
                ("The Fool", f"Create a highly detailed Tarot card featuring The Fool, in {style} style, Intricate, flowing lines, pastel colors, and elegant, decorative elements."),
                ("The Magician", f"Create a Tarot  depicting The Magician, card in {style} style, Dark, mysterious, with ornate, medieval-inspired details."), 
                ("The High Priestess", f"Create a highly detailed Tarot card  showing The High Priestess, in {style} style, Soft, ethereal, with delicate, flowing colors."),
                ("The Empress", f"Create a highly detailed Tarot card  illustrating The Empress, in {style} style, Mechanical, Victorian, with gears, cogs, and brass elements."),
                ("The Emperor", f"Create a highly detailed Tarot card  portraying The Emperor in {style} style,, Futuristic, neon lights, with a gritty, urban atmosphere."),
                ("The Hierophant", f"Create a highly detailed Tarot card  featuring The Hierophant, in {style} style, Aged, sepia tones, with classic, old-world charm."),
                ("The Lovers", f"Create a highly detailed Tarot card  depicting The Lovers, in {style} style, Magical, otherworldly, with vibrant, enchanting colors."),
                ("The Chariot", f"Create a highly detailed Tarot card  showing The Chariot, in {style} style, Clean, simple lines, with a modern, uncluttered look."),
                ("Strength", f"Create a highly detailed Tarot card illustrating Strength, in {style} style, Dreamlike, bizarre, with unexpected, imaginative elements."),
                ("The Hermit", f"Create a highly detailed Tarot card  portraying The Hermit, in {style} style, Bold, geometric shapes, with a focus on color and form."),
                ("The Wheel of Fortune", f"Create a highly detailed Tarot card  featuring The Wheel of Fortune, in {style} style, Bright, bold colors, with a playful, comic book feel."),
                ("Justice", f"Create a highly detailed Tarot card  depicting Justice, in {style} style, Classical, detailed, with rich, historical elements."),
                ("The Hanged Man", f"Create a highly detailed Tarot card  showing The Hanged Man, in {style} style, Vibrant, expressive, with dynamic, exaggerated features."),
                ("Death", f"Create a highly detailed Tarot card  illustrating Death, in {style} style, Soft, blurred edges, with a focus on light and color."),
                ("Temperance", f"Create a highly detailed Tarot card  portraying Temperance, in {style} style, Nostalgic, with bold, vintage colors and patterns."),
                ("The Devil", f"Create a highly detailed Tarot card featuring The Devil, in {style} style, Ornate, detailed, with a dark, elegant atmosphere."),
                ("The Tower", f"Create a highly detailed Tarot card  depicting The Tower, in {style} style, Sleek, modern, with advanced, high-tech elements."),
                ("The Star", f"Create a highly detailed Tarot card showing The Star, in {style} style, Intricate, knotwork designs, with earthy, natural colors."),
                ("The Moon", f"Create a highly detailed Tarot card illustrating The Moon, in {style} style, Bold, dynamic lines, with vibrant, action-packed scenes."),
                ("The Sun", f"Create a highly detailed Tarot card portraying The Sun, in {style} style, Free-spirited, colorful, with eclectic, artistic elements."),
                ("Judgment", f"Create a highly detailed Tarot card featuring Judgment, in {style} style, Historical, detailed, with rich, period-specific elements."),
                ("The World", f"Create a highly detailed Tarot card depicting The World, in {style} style, Bright, swirling colors, with a trippy, mind-bending feel."),
                ("The Ace of Cups", f"Create a highly detailed Tarot card showing The Ace of Cups, in {style} style, Bold, geometric patterns, with earthy, natural tones."),
                ("The King of Swords", f"Create a highly detailed Tarot card illustrating The King of Swords, in {style} style, Ornate, luxurious, with rich, detailed elements."),
                ("The Queen of Pentacles", f"Create a highly detailed Tarot card portraying The Queen of Pentacles, in {style} style, Modern, sleek, with a focus on simplicity and elegance."),
                ("The Ace of Wands", f"Create a highly detailed Tarot card depicting The Ace of Wands, in {style} style, A radiant wooden wand bursting with new life and energy, ornate border, mystical atmosphere."),
                ("The Two of Wands", f"Create a highly detailed Tarot card depicting The Two of Wands, in {style} style, A figure surveying distant lands while holding two wands, rich symbolism, decorative frame."),
                ("The Three of Wands", f"Create a highly detailed Tarot card depicting The Three of Wands, in {style} style, A traveler overlooking the sea and distant horizons, ornate details, mystical setting."),
                ("The Four of Wands", f"Create a highly detailed Tarot card depicting The Four of Wands, in {style} style, Four flowering wands forming a ceremonial archway, joyful celebration, elegant border."),
                ("The Five of Wands", f"Create a highly detailed Tarot card depicting The Five of Wands, in {style} style, Five figures engaged in symbolic competition with wands, dynamic composition."),
                ("The Six of Wands", f"Create a highly detailed Tarot card depicting The Six of Wands, in {style} style, A triumphant rider carrying a victory wreath atop a wand, regal and ornate."),
                ("The Seven of Wands", f"Create a highly detailed Tarot card depicting The Seven of Wands, in {style} style, A lone defender standing firm against adversity, dramatic perspective."),
                ("The Eight of Wands", f"Create a highly detailed Tarot card depicting The Eight of Wands, in {style} style, Eight flying wands racing through the sky, swift movement, magical energy."),
                ("The Nine of Wands", f"Create a highly detailed Tarot card depicting The Nine of Wands, in {style} style, A weary guardian standing watch with nine wands, determined expression."),
                ("The Ten of Wands", f"Create a highly detailed Tarot card depicting The Ten of Wands, in {style} style, A burdened traveler carrying ten heavy wands, richly symbolic artwork."),
                ("The Page of Wands", f"Create a highly detailed Tarot card depicting The Page of Wands, in {style} style, A youthful messenger holding a flowering wand, adventurous spirit."),
                ("The Knight of Wands", f"Create a highly detailed Tarot card depicting The Knight of Wands, in {style} style, A fearless knight charging forward on horseback with a blazing wand."),
                ("The Queen of Wands", f"Create a highly detailed Tarot card depicting The Queen of Wands, in {style} style, A confident queen seated with a flowering wand and sunflower, elegant composition."),
                ("The King of Wands", f"Create a highly detailed Tarot card depicting The King of Wands, in {style} style, A powerful king seated upon a carved throne holding a flaming wand."),
                ("The Two of Cups", f"Create a highly detailed Tarot card depicting The Two of Cups, in {style} style, Two figures exchanging golden cups beneath a mystical caduceus, harmonious design."),
                ("The Three of Cups", f"Create a highly detailed Tarot card depicting The Three of Cups, in {style} style, Three joyful companions raising cups in celebration, vibrant decorative border."),
                ("The Four of Cups", f"Create a highly detailed Tarot card depicting The Four of Cups, in {style} style, A contemplative figure ignoring a mystical cup offered from the clouds."),
                ("The Five of Cups", f"Create a highly detailed Tarot card depicting The Five of Cups, in {style} style, A sorrowful figure mourning spilled cups while hope remains behind."),
                ("The Six of Cups", f"Create a highly detailed Tarot card depicting The Six of Cups, in {style} style, Two children exchanging flower-filled cups, nostalgic and peaceful."),
                ("The Seven of Cups", f"Create a highly detailed Tarot card depicting The Seven of Cups, in {style} style, Seven floating cups filled with magical visions and mysterious treasures."),
                ("The Eight of Cups", f"Create a highly detailed Tarot card depicting The Eight of Cups, in {style} style, A solitary traveler leaving eight cups beneath a moonlit sky."),
                ("The Nine of Cups", f"Create a highly detailed Tarot card depicting The Nine of Cups, in {style} style, A contented figure seated proudly before nine golden cups, luxurious atmosphere."),
                ("The Ten of Cups", f"Create a highly detailed Tarot card depicting The Ten of Cups, in {style} style, A joyful family beneath a rainbow of ten shining cups, idyllic scenery."),
                ("The Page of Cups", f"Create a highly detailed Tarot card depicting The Page of Cups, in {style} style, A youthful dreamer holding a cup with a mystical fish emerging."),
                ("The Knight of Cups", f"Create a highly detailed Tarot card depicting The Knight of Cups, in {style} style, A graceful knight riding calmly while carrying an ornate cup."),
                ("The Queen of Cups", f"Create a highly detailed Tarot card depicting The Queen of Cups, in {style} style, A serene queen holding an elaborately carved chalice beside tranquil waters."),
                ("The King of Cups", f"Create a highly detailed Tarot card depicting The King of Cups, in {style} style, A wise king seated upon a throne floating above the sea with a sacred cup."),
                ("The Ace of Swords", f"Create a highly detailed Tarot card depicting The Ace of Swords, in {style} style, A divine sword crowned with light emerging from the clouds."),
                ("The Two of Swords", f"Create a highly detailed Tarot card depicting The Two of Swords, in {style} style, A blindfolded figure crossing two swords beneath the moon."),
                ("The Three of Swords", f"Create a highly detailed Tarot card depicting The Three of Swords, in {style} style, A heart pierced by three swords beneath storm clouds, emotionally powerful."),
                ("The Four of Swords", f"Create a highly detailed Tarot card depicting The Four of Swords, in {style} style, A peaceful knight resting within an ancient sanctuary."),
                ("The Five of Swords", f"Create a highly detailed Tarot card depicting The Five of Swords, in {style} style, A victorious figure gathering abandoned swords after conflict."),
                ("The Six of Swords", f"Create a highly detailed Tarot card depicting The Six of Swords, in {style} style, A quiet boat journey carrying six swords across calm waters."),
                ("The Seven of Swords", f"Create a highly detailed Tarot card depicting The Seven of Swords, in {style} style, A clever figure quietly carrying away five swords under cover of darkness."),
                ("The Eight of Swords", f"Create a highly detailed Tarot card depicting The Eight of Swords, in {style} style, A bound figure surrounded by eight swords, mysterious and symbolic."),
                ("The Nine of Swords", f"Create a highly detailed Tarot card depicting The Nine of Swords, in {style} style, A distressed figure awakening from troubling dreams beneath nine swords."),
                ("The Ten of Swords", f"Create a highly detailed Tarot card depicting The Ten of Swords, in {style} style, A dramatic sunrise beyond a fallen figure pierced by ten swords."),
                ("The Page of Swords", f"Create a highly detailed Tarot card depicting The Page of Swords, in {style} style, A vigilant youth holding a raised sword against the wind."),
                ("The Knight of Swords", f"Create a highly detailed Tarot card depicting The Knight of Swords, in {style} style, A fearless knight charging into battle beneath stormy skies."),
                ("The Queen of Swords", f"Create a highly detailed Tarot card depicting The Queen of Swords, in {style} style, A wise queen seated upon a throne holding an upright sword."),
                ("The King of Swords", f"Create a highly detailed Tarot card depicting The King of Swords, in {style} style, A noble king seated confidently with an ornate sword and regal authority."),
                ("The Ace of Pentacles", f"Create a highly detailed Tarot card depicting The Ace of Pentacles, in {style} style, A glowing golden pentacle emerging from the clouds above a flourishing garden."),
                ("The Two of Pentacles", f"Create a highly detailed Tarot card depicting The Two of Pentacles, in {style} style, A figure skillfully balancing two pentacles joined by an infinity ribbon."),
                ("The Three of Pentacles", f"Create a highly detailed Tarot card depicting The Three of Pentacles, in {style} style, Skilled artisans collaborating within a magnificent cathedral."),
                ("The Four of Pentacles", f"Create a highly detailed Tarot card depicting The Four of Pentacles, in {style} style, A guarded figure securely holding four golden pentacles."),
                ("The Five of Pentacles", f"Create a highly detailed Tarot card depicting The Five of Pentacles, in {style} style, Two travelers passing a glowing cathedral window during winter."),
                ("The Six of Pentacles", f"Create a highly detailed Tarot card depicting The Six of Pentacles, in {style} style, A generous benefactor distributing golden pentacles with balanced scales."),
                ("The Seven of Pentacles", f"Create a highly detailed Tarot card depicting The Seven of Pentacles, in {style} style, A gardener patiently examining a flourishing pentacle tree."),
                ("The Eight of Pentacles", f"Create a highly detailed Tarot card depicting The Eight of Pentacles, in {style} style, A master craftsman carefully engraving golden pentacles."),
                ("The Nine of Pentacles", f"Create a highly detailed Tarot card depicting The Nine of Pentacles, in {style} style, An elegant noblewoman standing within a lush vineyard accompanied by a falcon."),
                ("The Ten of Pentacles", f"Create a highly detailed Tarot card depicting The Ten of Pentacles, in {style} style, A prosperous family surrounded by ten golden pentacles within an ancient estate."),
                ("The Page of Pentacles", f"Create a highly detailed Tarot card depicting The Page of Pentacles, in {style} style, A thoughtful youth admiring a glowing golden pentacle."),
                ("The Knight of Pentacles", f"Create a highly detailed Tarot card depicting The Knight of Pentacles, in {style} style, A steadfast knight holding a golden pentacle atop a powerful horse."),
                ("The Queen of Pentacles", f"Create a highly detailed Tarot card depicting The Queen of Pentacles, in {style} style, A graceful queen seated upon a throne holding a richly decorated pentacle."),
                ("The King of Pentacles", f"Create a highly detailed Tarot card depicting The King of Pentacles, in {style} style, A prosperous king seated upon an ornate throne surrounded by symbols of abundance.")
            ]
            for card_name, card_prompt in cards:
                self.prompts.append({
                    "style": style,
                    "card": card_name,
                    "prompt_body": card_prompt
                })
        self.total_count = len(self.prompts)

    def start(self, use_api_server=True, api_url="http://127.0.0.1:5000/api/generate", seed_start=12345, steps=4, cfg=1.1, model=""):
        with self.lock:
            self.use_api_server = use_api_server
            self.api_url = api_url
            self.steps = steps
            self.cfg = cfg
            self.model = model
            
            if self.status == "generating":
                return
            
            self.status = "generating"
            
            if not self.thread or not self.thread.is_alive():
                # Re-sync seed index
                self.active_seed = seed_start + self.current_index
                self.thread = threading.Thread(target=self._run_loop, daemon=True)
                self.thread.start()

    def pause(self):
        with self.lock:
            if self.status == "generating":
                self.status = "paused"

    def reset(self):
        with self.lock:
            self.status = "idle"
            self.current_index = 0
            self.db = {"runs": []}
            self.save_db()
            # Clean directory images matching tarot_img_*.png
            for f in os.listdir(self.output_dir):
                if f.startswith("tarot_img_") and f.endswith(".png"):
                    try:
                        os.remove(os.path.join(self.output_dir, f))
                    except Exception:
                        pass

    def get_state(self):
        with self.lock:
            return {
                "status": self.status,
                "current_index": self.current_index,
                "total_count": self.total_count,
                "active_style": self.active_style,
                "active_card": self.active_card,
                "active_prompt": self.active_prompt,
                "active_seed": self.active_seed,
                "use_api_server": self.use_api_server,
                "api_url": self.api_url,
                "steps": self.steps,
                "cfg": self.cfg,
                "model": self.model,
                "runs": self.db.get("runs", [])
            }

    def _run_loop(self):
        local_pipe = None
        ic("Autopilot loop started")
        
        while True:
            with self.lock:
                if self.status != "generating":
                    ic("Autopilot status changed, exiting loop", self.status)
                    break
                if self.current_index >= self.total_count:
                    self.status = "completed"
                    ic("Autopilot complete!")
                    break
                
                task = self.prompts[self.current_index]
                self.active_style = task["style"]
                self.active_card = task["card"]
                self.active_prompt = (
                    f"Masterpiece, {task['prompt_body']}, sharp focus, "
                    f"illustration, shallow depth of field, ultra detailed face"
                )
                seed = self.active_seed
                current_idx = self.current_index
                use_api = self.use_api_server
                api_url = self.api_url
                steps = self.steps
                cfg = self.cfg
                model = self.model
            
            success = False
            error_message = ""
            filename = f"tarot_img_{current_idx+1:05d}.png"
            filepath = os.path.join(self.output_dir, filename)
            
            ic(f"Generating card {current_idx+1}/{self.total_count} using backend: {'API' if use_api else 'Local CPU'}")
            
            try:
                if use_api:
                    payload = {
                        "prompt": self.active_prompt,
                        "negative_prompt": "bad anatomy, extra limbs, blurry, low quality, watermark, text, deformed face, mutated hands, worst quality, NSFW, nudity",
                        "seed": seed,
                        "steps": steps,
                        "guidance_scale": cfg,
                        "width": 352,
                        "height": 512,
                        "model": model
                    }
                    response = requests.post(api_url, json=payload, timeout=(500))
                    if response.status_code == 200:
                        data = response.json()
                        image_url = data.get("imageUrl") or data.get("image_url")
                        if image_url and "," in image_url:
                            image_data = image_url.split(",", 1)[1]
                            image = Image.open(BytesIO(base64.b64decode(image_data)))
                            image.save(filepath)
                            success = True
                        else:
                            error_message = "Invalid image payload returned from SD Server API."
                    else:
                        error_message = f"SD Server API error code {response.status_code}: {response.text}"
                else:
                    # CPU Generation using local pipeline
                    if local_pipe is None:
                        ic("Lazy-loading StableDiffusionPipeline on CPU...")
                        from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
                        import torch
                        MODEL_FILE = "/home/jack/Desktop/Comfy-UI/models/checkpoints/xenogasmLCMEditionSFWNSFW_lcmV5.safetensors"
                        LORA_FILE = "/home/jack/Desktop/Comfy-UI/models/loras/more_details.safetensors"
                        
                        if not os.path.exists(MODEL_FILE):
                            raise FileNotFoundError(f"Model file not found at {MODEL_FILE}")
                        
                        local_pipe = StableDiffusionPipeline.from_single_file(
                            MODEL_FILE,
                            torch_dtype=torch.float32,
                            safety_checker=None,
                            requires_safety_checker=False
                        ).to("cpu")
                        local_pipe.enable_attention_slicing()
                        local_pipe.scheduler = DPMSolverMultistepScheduler.from_config(
                            local_pipe.scheduler.config,
                            use_karras_sigmas=True
                        )
                        if os.path.exists(LORA_FILE):
                            local_pipe.load_lora_weights(LORA_FILE, adapter_name="lora")
                            local_pipe.fuse_lora(lora_scale=0.1)
                        ic("Pipeline loaded on CPU successfully.")
                    
                    import torch
                    generator = torch.Generator(device="cpu").manual_seed(seed)
                    with torch.inference_mode():
                        image = local_pipe(
                            prompt=self.active_prompt,
                            negative_prompt="bad anatomy, extra limbs, blurry, low quality, watermark, text, deformed face, mutated hands, worst quality, NSFW, nudity, deformed fingers, out of frame.",
                            num_inference_steps=steps,
                            guidance_scale=cfg,
                            width=512,
                            height=768,
                            generator=generator
                        ).images[0]
                    image.save(filepath)
                    success = True
            except Exception as e:
                error_message = str(e)
                ic("Generation error:", e)
                
            if success:
                # Add to DB
                with self.lock:
                    self.db["runs"].append({
                        "image_id": current_idx + 1,
                        "file": filename,
                        "timestamp": datetime.now().isoformat(),
                        "style": self.active_style,
                        "card": self.active_card,
                        "prompt": self.active_prompt,
                        "seed": seed
                    })
                    self.save_db()
                    self.current_index += 1
                    self.active_seed += 1
                time.sleep(0.5)
            else:
                ic(f"Generation attempt failed: {error_message}")
                time.sleep(4)
                
            time.sleep(0.25)

# Initialize autopilot
autopilot = TarotAutopilot(JSON_DB, OUTPUT_FOLDER)

# Dashboard HTML template
DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Tarot Autopilot Studio</title>
    <!-- Google Fonts -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    
    <style>
        :root {
            --bg-base: #06050a;
            --bg-surface: #0e0a19;
            --bg-card: rgba(23, 17, 39, 0.7);
            --bg-card-hover: rgba(33, 25, 54, 0.85);
            --border-color: rgba(139, 92, 246, 0.15);
            --border-glow: rgba(139, 92, 246, 0.35);
            
            --text-primary: #f3f4f6;
            --text-secondary: #a78bfa;
            --text-muted: #6b7280;
            
            --primary: #8b5cf6;
            --primary-hover: #7c3aed;
            --primary-glow: rgba(139, 92, 246, 0.4);
            
            --accent: #06b6d4;
            --accent-hover: #0891b2;
            --accent-glow: rgba(6, 182, 212, 0.3);
            
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            
            --radius-sm: 8px;
            --radius-md: 14px;
            --radius-lg: 20px;
            
            --shadow-md: 0 10px 25px -5px rgba(0,0,0,0.5);
            --shadow-lg: 0 20px 40px -10px rgba(0,0,0,0.7);
            
            --transition-normal: 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Plus Jakarta Sans', sans-serif;
            background-color: var(--bg-base);
            color: var(--text-primary);
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            overflow-x: hidden;
            background-image: 
                radial-gradient(circle at 10% 10%, rgba(139, 92, 246, 0.08) 0%, transparent 40%),
                radial-gradient(circle at 90% 80%, rgba(6, 182, 212, 0.06) 0%, transparent 40%);
            background-attachment: fixed;
        }

        h1, h2, h3, h4 {
            font-family: 'Outfit', sans-serif;
            font-weight: 700;
            letter-spacing: -0.02em;
        }

        header {
            max-width: 440px; 
            width: 100%;
            margin-right: auto;
            margin-left: auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 10px, 10px;
            background-color: rgba(14, 10, 25, 0.6);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border-bottom: 1px solid var(--border-color);
            position: sticky;
            top: 0;
            z-index: 100;
        }

        .logo-container {
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }

        .logo-icon {
            width: 2.5rem;
            height: 2.5rem;
            background: linear-gradient(135deg, var(--primary) 0%, var(--accent) 100%);
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.4rem;
            color: white;
            box-shadow: 0 0 15px var(--primary-glow);
        }

        .logo-text {
            font-size: 1.2rem;
            font-weight: 800;
            background: linear-gradient(to right, #ffffff, #c084fc);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .status-badge {
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.8rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            background: rgba(139, 92, 246, 0.15);
            color: #d8b4fe;
            padding: 0.35rem 0.75rem;
            border-radius: 25px;
            border: 1px solid rgba(139, 92, 246, 0.3);
        }

        .pulse-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background-color: var(--success);
            box-shadow: 0 0 10px var(--success);
        }

        .pulse-dot.generating {
            animation: pulse-anim 1.5s infinite;
            background-color: var(--success);
        }

        .pulse-dot.paused {
            background-color: var(--warning);
            box-shadow: 0 0 10px var(--warning);
        }

        .pulse-dot.idle {
            background-color: var(--text-muted);
            box-shadow: none;
        }

        @keyframes pulse-anim {
            0% { transform: scale(0.9); opacity: 0.6; }
            50% { transform: scale(1.2); opacity: 1; box-shadow: 0 0 14px var(--success); }
            100% { transform: scale(0.9); opacity: 0.6; }
        }

        main {
            display: flex;
            flex-direction: column;
            flex-grow: 1;
            max-width: 440px; 
            width: 100%;
            margin: 0 auto;
            gap: 1.5rem;
            padding: 1.5rem;
            height: auto;
        }

        .card {
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-md);
            padding: 1.5rem;
            box-shadow: var(--shadow-md);
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            display: flex;
            flex-direction: column;
            gap: 1.25rem;
        }

        .card-title {
            font-size: 1.2rem;
            font-weight: 700;
            color: white;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
            padding-bottom: 0.5rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .control-group {
            display: flex;
            flex-direction: column;
            gap: 0.5rem;
        }

        label {
            font-size: 0.85rem;
            font-weight: 600;
            color: var(--text-secondary);
        }

        input, select {
            width: 100%;
            background-color: rgba(10, 8, 20, 0.8);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-sm);
            color: var(--text-primary);
            padding: 0.6rem 0.75rem;
            font-family: inherit;
            font-size: 0.9rem;
            outline: none;
            transition: all var(--transition-normal);
        }

        input:focus, select:focus {
            border-color: var(--primary);
            box-shadow: 0 0 10px rgba(139, 92, 246, 0.2);
        }

        .btn-container {
            display: grid;
            grid-template-columns: 1fr;
            gap: 0.75rem;
        }

        .btn-row {
            display: flex;
            gap: 0.75rem;
        }

        .btn {
            flex: 1;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 0.5rem;
            background: linear-gradient(135deg, var(--primary) 0%, #7c3aed 100%);
            color: white;
            border: none;
            border-radius: var(--radius-sm);
            padding: 0.75rem 1rem;
            font-family: inherit;
            font-size: 0.9rem;
            font-weight: 700;
            cursor: pointer;
            transition: all var(--transition-normal);
            box-shadow: 0 4px 12px var(--primary-glow);
        }

        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(139, 92, 246, 0.5);
        }

        .btn:active {
            transform: translateY(1px);
        }

        .btn-accent {
            background: linear-gradient(135deg, var(--accent) 0%, var(--accent-hover) 100%);
            box-shadow: 0 4px 12px var(--accent-glow);
        }

        .btn-accent:hover {
            box-shadow: 0 6px 20px rgba(6, 182, 212, 0.5);
        }

        .btn-danger {
            background: linear-gradient(135deg, var(--danger) 0%, #dc2626 100%);
            box-shadow: 0 4px 12px rgba(239, 68, 68, 0.2);
        }

        .btn-danger:hover {
            box-shadow: 0 6px 20px rgba(239, 68, 68, 0.4);
        }

        .btn-secondary {
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--border-color);
            color: white;
            box-shadow: none;
        }

        .btn-secondary:hover {
            background: rgba(255, 255, 255, 0.1);
            border-color: var(--border-glow);
        }

        .btn:disabled {
            opacity: 0.4;
            cursor: not-allowed;
            transform: none !important;
            box-shadow: none !important;
        }

        /* Status monitor styling */
        .progress-container {
            width: 100%;
            background: rgba(255, 255, 255, 0.05);
            border-radius: 99px;
            height: 10px;
            overflow: hidden;
            position: relative;
        }

        .progress-bar {
            height: 100%;
            background: linear-gradient(to right, var(--primary), var(--accent));
            width: 0%;
            transition: width 0.5s ease;
            box-shadow: 0 0 10px var(--accent);
        }

        .monitor-details {
            background: rgba(0, 0, 0, 0.2);
            border-radius: var(--radius-sm);
            padding: 0.75rem;
            border: 1px solid rgba(255, 255, 255, 0.03);
            font-size: 0.85rem;
            display: flex;
            flex-direction: column;
            gap: 0.4rem;
        }

        .monitor-row {
            display: flex;
            justify-content: space-between;
        }

        .monitor-val {
            font-weight: 600;
            color: white;
        }

        .prompt-textarea {
            width: 100%;
            background: rgba(0, 0, 0, 0.3);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-sm);
            color: var(--text-secondary);
            padding: 0.5rem;
            font-size: 0.8rem;
            line-height: 1.4;
            resize: none;
            height: 135px;
            outline: none;
        }

        /* Live Preview container */
        .preview-box {
            width: 100%;
            aspect-ratio: 2/3;
            border: 1px solid var(--border-color);
            border-radius: var(--radius-sm);
            background: rgba(0, 0, 0, 0.4);
            display: flex;
            align-items: center;
            justify-content: center;
            position: relative;
            overflow: hidden;
        }

        .preview-img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            opacity: 0;
            transition: opacity var(--transition-normal);
        }

        .preview-img.loaded {
            opacity: 1;
        }

        .loader-spinner {
            width: 40px;
            height: 40px;
            border: 4px solid rgba(139, 92, 246, 0.1);
            border-top: 4px solid var(--primary);
            border-radius: 50%;
            animation: spin 1s linear infinite;
            position: absolute;
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        /* Gallery Grid section */
        .gallery-container {
            display: flex;
            flex-direction: column;
            gap: 1.5rem;
        }

        .filter-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            padding: 0.75rem 1.25rem;
            border-radius: var(--radius-sm);
        }

        .filter-select {
            width: auto;
            min-width: 200px;
            padding: 0.4rem 0.75rem;
            font-size: 0.85rem;
        }

        .grid-layout {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 1rem;
        }

        .tarot-card-item {
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-sm);
            overflow: hidden;
            box-shadow: var(--shadow-md);
            transition: all var(--transition-normal);
            position: relative;
            aspect-ratio: 2/3;
            cursor: pointer;
            animation: card-appear 0.5s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
        }

        @keyframes card-appear {
            0% { transform: scale(0.85); opacity: 0; }
            100% { transform: scale(1); opacity: 1; }
        }

        .tarot-card-item:hover {
            transform: translateY(-8px) scale(1.03);
            border-color: var(--border-glow);
            box-shadow: 0 15px 30px var(--primary-glow);
        }

        .tarot-card-item img {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }

        .tarot-info-overlay {
            position: absolute;
            bottom: 0;
            left: 0;
            right: 0;
            background: linear-gradient(to top, rgba(6, 5, 10, 0.95) 0%, rgba(6, 5, 10, 0.7) 70%, transparent 100%);
            padding: 1rem 0.75rem 0.75rem;
            display: flex;
            flex-direction: column;
            gap: 0.25rem;
            transform: translateY(25px);
            transition: transform var(--transition-normal);
        }

        .tarot-card-item:hover .tarot-info-overlay {
            transform: translateY(0);
        }

        .tarot-card-name {
            font-size: 0.5rem;
            font-weight: 700;
            color: white;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .tarot-card-style {
            font-size: 0.75rem;
            color: var(--text-secondary);
            font-weight: 600;
        }

        .tarot-card-seed {
            font-family: monospace;
            font-size: 0.65rem;
            color: var(--text-muted);
        }

        .card-details-modal {
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 10;
            background: rgba(6, 5, 10, 0.85);
            backdrop-filter: blur(8px);
            display: none;
            align-items: center;
            justify-content: center;
            z-index: 200;
            padding: 2rem;
        }

        .modal-content {
            background: var(--bg-surface);
            border: 1px solid var(--border-glow);
            border-radius: var(--radius-md);
            max-width: 400px;
            width: 100%;
            display: flex;
            flex-direction: column;
            overflow: hidden;
            box-shadow: var(--shadow-lg);
            position: relative;
        }

        .modal-close-btn {
            position: absolute;
            top: 1rem;
            right: 1rem;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid var(--border-color);
            color: white;
            width: 2rem;
            height: 2rem;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            font-weight: 700;
            z-index: 10;
        }

        .modal-close-btn:hover {
            background: var(--danger);
            border-color: var(--danger);
        }

        .modal-left img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            aspect-ratio: 2/3;
        }

        .modal-right {
            padding: 2rem;
            display: flex;
            flex-direction: column;
            gap: 1.5rem;
            justify-content: center;
        }

        .modal-prompt-box {
            background: rgba(0, 0, 0, 0.25);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-sm);
            padding: 1rem;
            font-size: 0.85rem;
            line-height: 1.5;
            color: var(--text-secondary);
            max-height: 150px;
            overflow-y: auto;
        }
    </style>
</head>
<body>
    <header>
        <div class="logo-container">
            <div class="logo-icon">🔮</div>
            <div>
                <h1 class="logo-text">Tarot Autopilot Studio</h1>
                <span style="font-size: 0.75rem; color: var(--text-muted);">Stable Diffusion Automation Dashboard</span>
            </div>
        </div>
        
        <div class="status-badge" id="global-status-container">
            <div class="pulse-dot" id="global-pulse"></div>
            <span id="global-status-text">Idle</span>
        </div>
    </header>

    <main>
        <!-- 1. Live Monitor Panel -->
        <div class="card" id="monitor-panel">
            <div class="card-title">
                <span>Live Monitor</span>
            </div>

            <div class="progress-container">
                <div class="progress-bar" id="generation-progress-bar"></div>
            </div>

            <div class="monitor-details">
                <div class="monitor-row">
                    <span>Progress:</span>
                    <span class="monitor-val" id="monitor-progress-text">0 / 575 (0%)</span>
                </div>
                <div class="monitor-row">
                    <span>Active Style:</span>
                    <span class="monitor-val" id="monitor-style">-</span>
                </div>
                <div class="monitor-row">
                    <span>Active Card:</span>
                    <span class="monitor-val" id="monitor-card">-</span>
                </div>
                <div class="monitor-row">
                    <span>Seed:</span>
                    <span class="monitor-val" id="monitor-seed">-</span>
                </div>
            </div>

            <div class="control-group">
                <label><span style="color:yellow;">Generating Next Prompt / Aprox 2.5-3 Minutes</span></label>
                <textarea class="prompt-textarea" id="monitor-prompt" readonly placeholder="Waiting to generate..."></textarea>
            </div>

            <div class="preview-box">
                <div class="loader-spinner" id="preview-spinner" style="display: none;"></div>
                <img class="preview-img" id="preview-image" src="" alt="Active preview">
            </div>
        </div>

        <!-- 2. Gallery Panel -->
        <div class="gallery-container">
            <div class="filter-bar">
                <h2 style="font-size: 1.1rem; margin-bottom: 0;">Tarot Gallery</h2>
                <select class="filter-select" id="style-filter" onchange="filterGallery(this.value)" style="min-width: 140px; font-size: 0.8rem; padding: 0.35rem 0.5rem; width: auto; margin: 0;">
                    <option value="all">All Styles</option>
                </select>
            </div>

            <div class="grid-layout" id="gallery-grid">
                <!-- Dynamically populated -->
            </div>
        </div>

        <!-- 3. Control Center Card -->
        <div class="card" id="control-panel">
            <div class="card-title">
                <span>Control Center</span>
            </div>
            
            <div id="control-fields" style="display: flex; flex-direction: column; gap: 1.25rem; margin-top: 0.5rem;">
                <div class="control-group">
                    <label>Backend Source</label>
                    <select id="backend-select" onchange="toggleBackend(this.value)">
                        <option value="api">SD API Server (Port 5000)</option>
                        <option value="cpu">Local Python Diffusers (CPU)</option>
                    </select>
                </div>

                <div class="control-group" id="api-url-group">
                    <label>SD Server API URL</label>
                    <input type="text" id="api-url-input" value="http://127.0.0.1:5000/api/generate">
                </div>

                <div class="control-group" id="model-select-group">
                    <label>SD Model Checkpoint</label>
                    <select id="model-select">
                        <option value="">(Loading models...)</option>
                    </select>
                </div>

                <div class="btn-row">
                    <div class="control-group" style="flex: 1;">
                        <label>Steps</label>
                        <input type="number" id="steps-input" value="4" min="1" max="100">
                    </div>
                    <div class="control-group" style="flex: 1;">
                        <label>CFG Scale</label>
                        <input type="number" id="cfg-input" value="1.1" step="0.1" min="0.5" max="20.0">
                    </div>
                </div>

                <div class="control-group">
                    <label>Starting Seed</label>
                    <input type="number" id="seed-input" value="12345">
                </div>

                <div class="btn-container">
                    <button class="btn btn-accent" id="start-btn" onclick="startAutopilot()">⚡ Start Autopilot</button>
                    <div class="btn-row">
                        <button class="btn btn-secondary" id="pause-btn" onclick="pauseAutopilot()" disabled>⏸ Pause</button>
                        <button class="btn btn-danger" id="reset-btn" onclick="resetAutopilot()">🔄 Reset</button>
                    </div>
                </div>
            </div>
        </div>
    </main>

    <!-- Details Modal -->
    <div class="card-details-modal" id="details-modal" onclick="closeModal()">
        <div class="modal-content" onclick="event.stopPropagation()">
            <div class="modal-close-btn" onclick="closeModal()">&times;</div>
            <div class="modal-left">
                <img id="modal-img" src="" alt="Full size card">
            </div>
            <div class="modal-right">
                <div>
                    <h2 id="modal-card-name" style="font-size: 1.8rem; margin-bottom: 0.25rem;">The Fool</h2>
                    <span id="modal-style" style="font-size: 1.1rem; color: var(--text-secondary); font-weight: 600;">Gothic Style</span>
                </div>
                
                <div class="monitor-details">
                    <div class="monitor-row">
                        <span>Image ID:</span>
                        <span class="monitor-val" id="modal-id">#12</span>
                    </div>
                    <div class="monitor-row">
                        <span>Seed:</span>
                        <span class="monitor-val" id="modal-seed">12347</span>
                    </div>
                    <div class="monitor-row">
                        <span>Generated At:</span>
                        <span class="monitor-val" id="modal-time">2026-07-08 14:00</span>
                    </div>
                </div>

                <div class="control-group">
                    <label>Full Prompt</label>
                    <div class="modal-prompt-box" id="modal-prompt">Prompt text...</div>
                </div>
            </div>
        </div>
    </div>

    <!-- Scripts -->
    <script>
        let currentGallery = [];
        let activeFilter = 'all';
        let isPolling = true;

        // Backend Toggle
        function toggleBackend(val) {
            const apiGroup = document.getElementById('api-url-group');
            const modelGroup = document.getElementById('model-select-group');
            if (val === 'api') {
                apiGroup.style.display = 'flex';
                modelGroup.style.display = 'flex';
            } else {
                apiGroup.style.display = 'none';
                modelGroup.style.display = 'none';
            }
        }

        // Toggle Controls Card
        function toggleControls() {
            const fields = document.getElementById('control-fields');
            const chevron = document.getElementById('controls-chevron');
            if (fields.style.display === 'none') {
                fields.style.display = 'flex';
                chevron.textContent = '▲ Collapse';
            } else {
                fields.style.display = 'none';
                chevron.textContent = '▼ Expand';
            }
        }

        // Fetch updates from server
        async function fetchStatus() {
            if (!isPolling) return;
            try {
                const res = await fetch('/api/status');
                if (!res.ok) throw new Error('Status fetch failed');
                const data = await res.json();
                
                updateUI(data);
            } catch (err) {
                console.error(err);
            }
        }

        // Start Autopilot
        async function startAutopilot() {
            const backend = document.getElementById('backend-select').value;
            const apiUrl = document.getElementById('api-url-input').value;
            const steps = parseInt(document.getElementById('steps-input').value) || 4;
            const cfg = parseFloat(document.getElementById('cfg-input').value) || 1.1;
            const seed = parseInt(document.getElementById('seed-input').value) || 12345;
            const model = document.getElementById('model-select').value;

            try {
                const res = await fetch('/api/control', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        action: 'start',
                        use_api_server: backend === 'api',
                        api_url: apiUrl,
                        steps: steps,
                        cfg: cfg,
                        seed: seed,
                        model: model
                    })
                });
                if (res.ok) {
                    fetchStatus();
                }
            } catch (err) {
                console.error(err);
            }
        }

        // Load models list
        async function loadModels() {
            try {
                const res = await fetch('/api/sd-models');
                if (!res.ok) throw new Error('Failed to fetch models');
                const data = await res.json();
                
                const select = document.getElementById('model-select');
                select.innerHTML = '';
                
                if (data.models && data.models.length > 0) {
                    data.models.forEach(model => {
                        const opt = document.createElement('option');
                        opt.value = model;
                        opt.textContent = model;
                        if (model === data.active_model) {
                            opt.selected = true;
                        }
                        select.appendChild(opt);
                    });
                } else {
                    select.innerHTML = '<option value="">No models found</option>';
                }
            } catch (err) {
                console.error(err);
                document.getElementById('model-select').innerHTML = '<option value="">Error loading models</option>';
            }
        }

        // Pause Autopilot
        async function pauseAutopilot() {
            try {
                const res = await fetch('/api/control', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ action: 'pause' })
                });
                if (res.ok) fetchStatus();
            } catch (err) {
                console.error(err);
            }
        }

        // Reset Autopilot
        async function resetAutopilot() {
            if (!confirm('Are you sure you want to reset the autopilot? This will clear all generated images in this run!')) return;
            try {
                const res = await fetch('/api/control', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ action: 'reset' })
                });
                if (res.ok) {
                    currentGallery = [];
                    document.getElementById('gallery-grid').innerHTML = '';
                    fetchStatus();
                }
            } catch (err) {
                console.error(err);
            }
        }

        // Update UI Components
        function updateUI(data) {
            const statusText = document.getElementById('global-status-text');
            const pulseDot = document.getElementById('global-pulse');
            
            const statusUpper = data.status.charAt(0).toUpperCase() + data.status.slice(1);
            statusText.textContent = statusUpper;
            
            pulseDot.className = 'pulse-dot ' + data.status;

            const startBtn = document.getElementById('start-btn');
            const pauseBtn = document.getElementById('pause-btn');
            
            if (data.status === 'generating') {
                startBtn.disabled = true;
                pauseBtn.disabled = false;
                document.getElementById('preview-spinner').style.display = 'block';
            } else {
                startBtn.disabled = false;
                pauseBtn.disabled = true;
                document.getElementById('preview-spinner').style.display = 'none';
            }

            const progressPct = data.total_count > 0 ? (data.current_index / data.total_count) * 100 : 0;
            document.getElementById('generation-progress-bar').style.width = progressPct + '%';
            document.getElementById('monitor-progress-text').textContent = `${data.current_index} / ${data.total_count} (${progressPct.toFixed(1)}%)`;
            
            if (data.status === 'generating') {
                document.getElementById('monitor-style').textContent = data.active_style || '-';
                document.getElementById('monitor-card').textContent = data.active_card || '-';
                document.getElementById('monitor-seed').textContent = data.active_seed || '-';
                document.getElementById('monitor-prompt').value = data.active_prompt || '';
            } else if (data.status === 'completed') {
                document.getElementById('monitor-style').textContent = 'Completed!';
                document.getElementById('monitor-card').textContent = '-';
                document.getElementById('monitor-seed').textContent = '-';
                document.getElementById('monitor-prompt').value = 'All cards generated successfully.';
                document.getElementById('preview-spinner').style.display = 'none';
            } else {
                document.getElementById('monitor-style').textContent = '-';
                document.getElementById('monitor-card').textContent = '-';
                document.getElementById('monitor-seed').textContent = '-';
                document.getElementById('monitor-prompt').value = '';
                document.getElementById('preview-spinner').style.display = 'none';
            }

            syncGallery(data.runs);
        }

        function syncGallery(runs) {
            const grid = document.getElementById('gallery-grid');
            const filterSelect = document.getElementById('style-filter');
            
            const existingFilters = new Set();
            for (let i = 1; i < filterSelect.options.length; i++) {
                existingFilters.add(filterSelect.options[i].value);
            }
            
            runs.forEach(run => {
                if (run.style && !existingFilters.has(run.style)) {
                    const opt = document.createElement('option');
                    opt.value = run.style;
                    opt.textContent = run.style;
                    filterSelect.appendChild(opt);
                    existingFilters.add(run.style);
                }
            });

            const previewImg = document.getElementById('preview-image');
            if (runs.length > 0) {
                const lastRun = runs[runs.length - 1];
                const lastImgSrc = '/static/tarot_images/' + lastRun.file;
                if (previewImg.src !== window.location.origin + lastImgSrc) {
                    previewImg.src = lastImgSrc;
                    previewImg.classList.add('loaded');
                }
            } else {
                previewImg.src = '';
                previewImg.classList.remove('loaded');
            }

            if (runs.length !== currentGallery.length) {
                const currentFiles = new Set(currentGallery.map(r => r.file));
                const newItems = runs.filter(r => !currentFiles.has(r.file));

                newItems.forEach(item => {
                    const col = document.createElement('div');
                    col.className = 'tarot-card-item';
                    col.dataset.style = item.style;
                    col.onclick = () => openModal(item);
                    
                    if (activeFilter !== 'all' && item.style !== activeFilter) {
                        col.style.display = 'none';
                    }

                    col.innerHTML = `
                        <img src="/static/tarot_images/${item.file}" alt="${item.card}">
                        <div class="tarot-info-overlay">
                            <span class="tarot-card-name">${item.card}</span>
                            <span class="tarot-card-style">${item.style}</span>
                            <span class="tarot-card-seed">Seed: ${item.seed}</span>
                        </div>`;
                    grid.insertBefore(col, grid.firstChild);
                });

                // Limit the displayed images to the last 20 in the DOM
                while (grid.children.length > 20) {
                    grid.removeChild(grid.lastChild);
                }

                currentGallery = runs;
            }
        }

        function filterGallery(style) {
            activeFilter = style;
            const cards = document.querySelectorAll('.tarot-card-item');
            cards.forEach(card => {
                if (style === 'all' || card.dataset.style === style) {
                    card.style.display = 'block';
                } else {
                    card.style.display = 'none';
                }
            });
        }

        function openModal(item) {
            document.getElementById('modal-img').src = '/static/tarot_images/' + item.file;
            document.getElementById('modal-card-name').textContent = item.card;
            document.getElementById('modal-style').textContent = item.style + ' Style';
            document.getElementById('modal-id').textContent = '#' + item.image_id;
            document.getElementById('modal-seed').textContent = item.seed;
            
            const d = new Date(item.timestamp);
            document.getElementById('modal-time').textContent = d.toLocaleString();
            
            document.getElementById('modal-prompt').textContent = item.prompt;
            document.getElementById('details-modal').style.display = 'flex';
        }

        function closeModal() {
            document.getElementById('details-modal').style.display = 'none';
        }

        window.addEventListener('DOMContentLoaded', () => {
            loadModels();
            fetchStatus();
            setInterval(fetchStatus, 2000);
        });
    </script>
</body>
</html>
"""

# App routes
@app.route('/')
def dashboard():
    return render_template_string(DASHBOARD_HTML)

@app.route('/api/status')
def get_status():
    return jsonify(autopilot.get_state())

@app.route('/api/sd-models')
def get_sd_models():
    try:
        r = requests.get("http://127.0.0.1:5000/api/models", timeout=500)
        if r.status_code == 200:
            return jsonify(r.json())
    except Exception as e:
        ic("Error fetching models from SD Server:", e)
    
    models_list = []
    checkpoint_dir = "/home/jack/Desktop/Comfy-UI/models/checkpoints"
    if os.path.exists(checkpoint_dir):
        try:
            models_list = [f for f in os.listdir(checkpoint_dir) if f.endswith((".safetensors", ".ckpt"))]
        except Exception:
            pass
            
    if not models_list:
        models_list = [
            "comiccraftLCM_beta4.safetensors",
            "cyberrealisticLCM_cyberrealistic42.safetensors",
            "dreamshaper_8LCM.safetensors",
            "xenogasmLCMEditionSFWNSFW_lcmV5.safetensors",
            "realisticLCMBYStable_v10.safetensors",
            "photonLCM_v10.safetensors",
            "silversRealmixLCM_v10.safetensors",
            "frtMixmodelLCM_realisticV10.safetensors",
            "epicphotogasmLCM_ultimatefidelity.safetensors",
            "realmodelbase02LCM_v10.safetensors",
            "epicrealism_naturalSinRC1VAE.safetensors",
            "delusionsLCM_v20.safetensors",
            "truevisionLCM77_v10.safetensors",
            "xenoxtcLCMEditionArtToon_v10.safetensors",
            "photographerAlpha7_v10.safetensors"
        ]
        
    return jsonify({
        "models": models_list,
        "active_model": "xenogasmLCMEditionSFWNSFW_lcmV5.safetensors"
    })

@app.route('/api/control', methods=['POST'])
def control():
    data = request.json or {}
    action = data.get("action")
    
    if action == "start":
        use_api = data.get("use_api_server", True)
        api_url = data.get("api_url", "http://127.0.0.1:5000/api/generate")
        steps = int(data.get("steps", 4))
        cfg = float(data.get("cfg", 1.10))
        seed = int(data.get("seed", 12345))
        model = data.get("model", "")
        
        autopilot.start(
            use_api_server=use_api,
            api_url=api_url,
            seed_start=seed,
            steps=steps,
            cfg=cfg,
            model=model
        )
    elif action == "pause":
        autopilot.pause()
    elif action == "reset":
        autopilot.reset()
        
    return jsonify({"status": "success", "state": autopilot.get_state()})

if __name__ == '__main__':
    app.run(debug=True, host="0.0.0.0", port=5200, use_reloader=False)
