import pygame, json, random, time, os

# ---------------------------------------------------------------------------
# Path helper – works wherever the zip is extracted
# ---------------------------------------------------------------------------
BASE = os.path.dirname(os.path.abspath(__file__))

def asset(filename):
    return os.path.join(BASE, filename)


# ---------------------------------------------------------------------------
# Sprite
# ---------------------------------------------------------------------------
class GeEzCharacter(pygame.sprite.Sprite):
    def __init__(self, char, seq, font, speed, category):
        super().__init__()
        self.char  = char
        self.seq   = seq
        self.font  = font
        self.speed = speed
        colors = {
            "🔰Rookie":   (0, 180, 0),
            "🎮Veteran":  (0, 100, 255),
            "🗿Elite":    (160, 32, 240),
            "🍄Fun Mode": (255, 165, 0),
        }
        self.color = colors.get(category, (255, 255, 255))
        outline = 2
        base = self.font.render(self.char, True, self.color)
        w, h = base.get_width() + outline * 2, base.get_height() + outline * 2
        self.image = pygame.Surface((w, h), pygame.SRCALPHA)
        black = (0, 0, 0, 255)
        for dx in range(-outline, outline + 1):
            for dy in range(-outline, outline + 1):
                if dx == 0 and dy == 0:
                    continue
                o = self.font.render(self.char, True, black)
                self.image.blit(o, (outline + dx, outline + dy))
        self.image.blit(base, (outline, outline))
        self.rect = self.image.get_rect(x=random.randint(50, 900), y=-50)

    def update(self):
        self.rect.y += self.speed


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
class GameEngine:

    def _load_img(self, *names, size=None, alpha=False):
        for name in names:
            path = asset(name)
            if os.path.exists(path):
                try:
                    img = pygame.image.load(path)
                    if alpha:
                        img = img.convert_alpha()
                    if size:
                        img = pygame.transform.scale(img, size)
                    return img
                except Exception:
                    pass
        return None

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((1000, 700))
        pygame.display.set_caption("GeezType")
        self.clock = pygame.time.Clock()

        # Fonts – all loaded from the bundle folder
        try:
            self.geez_font = pygame.font.Font(asset("ebrima.ttf"), 80)
        except Exception:
            self.geez_font = pygame.font.SysFont("Ebrima", 80, bold=True)

        self.ui_font    = pygame.font.SysFont("Arial", 40, bold=True)
        self.small_font = pygame.font.SysFont("Arial", 28, bold=True)

        try:
            self.emoji_font = pygame.font.Font(asset("seguiemj-1.40-3d.ttf"), 40)
        except Exception:
            self.emoji_font = pygame.font.SysFont("Segoe UI Emoji", 40, bold=True)

        # Data
        with open(asset("geez_data.json"), "r", encoding="utf-8") as f:
            self.all_data = json.load(f)
        with open(asset("config.json"), "r", encoding="utf-8") as f:
            self.cfg = json.load(f)

        # Assets
        self.bg_menu  = self._load_img("menu_bg.png", "menu_bg.jpg", size=(1000, 700))
        self.bg_game  = self._load_img("game_bg.png", "game_bg.jpg", size=(1000, 700))
        self.back_img = self._load_img("back_btn.png", "back_btn.jpg", size=(100, 60), alpha=True)
        self.inf_img  = self._load_img("infinity.png", size=(60, 40), alpha=True)

        self.back_rect = pygame.Rect(880, 620, 100, 60)

        self.menu_options = ["🔰Rookie", "🎮Veteran", "🗿Elite", "🍄Fun Mode"]
        self.selected_idx = 0
        self._reset_state()

    def _reset_state(self):
        self.state        = "MENU"
        self.level        = "🔰Rookie"
        self.base_level   = "🔰Rookie"
        self.score        = 0
        self.buffer       = ""
        self.lives        = 6
        self.sprites      = pygame.sprite.Group()
        self.last_spawn   = 0
        self.reward_msg   = ""
        self.reward_timer = 0
        self.go_msg_idx   = 0
        self.triggered_milestones = set()

    def _start_game(self, level, fun_mode=False):
        self.sprites.empty()
        self.buffer       = ""
        self.score        = 0
        self.reward_msg   = ""
        self.reward_timer = 0
        self.triggered_milestones = set()

        if fun_mode:
            self.level      = "🍄Fun Mode"
            self.base_level = level
            self.lives      = 0
        else:
            self.level      = level
            self.base_level = level
            self.lives      = self.cfg["lives"].get(level, 3)

        self.last_spawn = time.time()
        self.state      = "PLAYING"

    def _points_for_hit(self):
        if self.level == "🍄Fun Mode":
            return self.cfg["points"].get(self.base_level, 10)
        return self.cfg["points"].get(self.level, 10)

    def _spawn_char(self):
        cat = self.base_level if self.level == "🍄Fun Mode" else self.level
        if cat not in self.all_data:
            cat = list(self.all_data.keys())[0]
        seq   = random.choice(list(self.all_data[cat].keys()))
        char  = self.all_data[cat][seq]
        speed = {"🔰Rookie": 2, "🎮Veteran": 3, "🗿Elite": 4}.get(cat, 2)
        self.sprites.add(GeEzCharacter(char, seq, self.geez_font, speed, cat))

    def _check_rewards(self):
        for threshold_str, msg in self.cfg.get("rewards", {}).items():
            try:
                threshold = int(threshold_str)
            except ValueError:
                continue
            if self.score >= threshold and threshold not in self.triggered_milestones:
                self.triggered_milestones.add(threshold)
                self.reward_msg   = msg
                self.reward_timer = time.time()

    def _next_go_msg(self):
        msgs = self.cfg.get("game_overs", ["GAME OVER"])
        msg  = msgs[self.go_msg_idx % len(msgs)]
        self.go_msg_idx += 1
        return msg

    def _strip(self, text):
        """Remove non-ASCII characters (emojis) for fonts that can't render them."""
        return text.encode("ascii", "ignore").decode("ascii").strip()

    def _draw_text_right(self, font, text, color, right_x, y):
        surf = font.render(text, True, color)
        self.screen.blit(surf, (right_x - surf.get_width(), y))

    def _draw_centered(self, font, text, color, cx, y):
        surf = font.render(text, True, color)
        self.screen.blit(surf, (cx - surf.get_width() // 2, y))

    def _draw_outlined(self, font, text, color, outline_color, cx, y, outline=2):
        for dx in range(-outline, outline + 1):
            for dy in range(-outline, outline + 1):
                if dx == 0 and dy == 0:
                    continue
                surf = font.render(text, True, outline_color)
                self.screen.blit(surf, (cx - surf.get_width() // 2 + dx, y + dy))
        surf = font.render(text, True, color)
        self.screen.blit(surf, (cx - surf.get_width() // 2, y))

    def _draw_button(self, text, rect, bg, fg):
        pygame.draw.rect(self.screen, bg, rect, border_radius=8)
        pygame.draw.rect(self.screen, fg, rect, 2, border_radius=8)
        surf = self.ui_font.render(text, True, fg)
        self.screen.blit(surf, surf.get_rect(center=rect.center))

    def run(self):
        btn_fun  = pygame.Rect(250, 430, 220, 55)
        btn_back = pygame.Rect(530, 430, 160, 55)
        current_go_msg = self.cfg.get("game_overs", ["GAME OVER"])[0]

        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if self.state == "MENU":
                        if event.key == pygame.K_UP:
                            self.selected_idx = (self.selected_idx - 1) % len(self.menu_options)
                        elif event.key == pygame.K_DOWN:
                            self.selected_idx = (self.selected_idx + 1) % len(self.menu_options)
                        elif event.key == pygame.K_RETURN:
                            chosen = self.menu_options[self.selected_idx]
                            self._start_game(chosen, fun_mode=(chosen == "🍄Fun Mode"))

                    elif self.state == "PLAYING":
                        if event.key == pygame.K_BACKSPACE:
                            self.buffer = self.buffer[:-1]
                        elif event.key == pygame.K_SPACE:
                            self.buffer = ""
                        elif event.unicode and event.unicode.isprintable():
                            self.buffer += event.unicode

                    elif self.state == "GAME_OVER":
                        if event.key == pygame.K_RETURN:
                            self.state = "MENU"

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if self.state == "PLAYING" and self.back_rect.collidepoint(pos):
                        self.state = "MENU"
                    elif self.state == "MILESTONE":
                        if btn_fun.collidepoint(pos):
                            self._start_game(self.base_level, fun_mode=True)
                        elif btn_back.collidepoint(pos):
                            self.state = "MENU"
                    elif self.state == "GAME_OVER":
                        self.state = "MENU"

            if self.state == "PLAYING":
                now = time.time()

                for sprite in list(self.sprites):
                    if self.buffer == sprite.seq:
                        sprite.kill()
                        self.buffer = ""
                        self.score += self._points_for_hit()
                        self._check_rewards()
                    elif sprite.rect.y > 700:
                        sprite.kill()
                        if self.level != "🍄Fun Mode":
                            self.lives -= 1

                if self.reward_msg and now - self.reward_timer > 2:
                    self.reward_msg = ""

                if self.level != "🍄Fun Mode" and self.lives <= 0:
                    current_go_msg = self._next_go_msg()
                    self.state = "GAME_OVER"

                if self.level != "🍄Fun Mode" and self.score >= 1000 and "milestone" not in self.triggered_milestones:
                    self.triggered_milestones.add("milestone")
                    self.state = "MILESTONE"

                if now - self.last_spawn > 1.5:
                    self._spawn_char()
                    self.last_spawn = now

                self.sprites.update()

            # ── rendering ─────────────────────────────────────────────────
            self.screen.fill((10, 10, 10))

            if self.state == "MENU":
                if self.bg_menu:
                    self.screen.blit(self.bg_menu, (0, 0))
                self._draw_outlined(self.geez_font, "GeezType", (255, 255, 255), (0, 0, 0), 500, 80, outline=3)
                for i, opt in enumerate(self.menu_options):
                    color = (255, 220, 0) if i == self.selected_idx else (220, 220, 220)
                    surf  = self.emoji_font.render(opt, True, color)
                    self.screen.blit(surf, (500 - surf.get_width() // 2, 220 + i * 80))
                hint = self.small_font.render("↑ ↓ to select  •  Enter to start", True, (150, 150, 150))
                self.screen.blit(hint, hint.get_rect(centerx=500, y=620))

            elif self.state == "PLAYING":
                if self.bg_game:
                    self.screen.blit(self.bg_game, (0, 0))
                self.sprites.draw(self.screen)

                if self.level == "🍄Fun Mode":
                    if self.inf_img:
                        self.screen.blit(self.inf_img, (20, 20))
                    else:
                        self.screen.blit(self.ui_font.render("∞", True, (255, 165, 0)), (20, 20))
                else:
                    hearts = self.emoji_font.render("❤️" * self.lives, True, (255, 60, 60))
                    self.screen.blit(hearts, (20, 20))

                self._draw_text_right(self.ui_font, str(self.score), (0, 0, 0), 980, 20)

                if self.reward_msg:
                    self._draw_outlined(self.emoji_font, self._strip(self.reward_msg), (255, 255, 255), (0, 0, 0), 500, 60, outline=2)

                buf_surf = self.geez_font.render(self.buffer, True, (80, 200, 255))
                self.screen.blit(buf_surf, (30, 610))

                if self.back_img:
                    self.screen.blit(self.back_img, self.back_rect)
                else:
                    self._draw_button("Back", self.back_rect, (60, 60, 60), (220, 220, 220))

            elif self.state == "MILESTONE":
                if self.bg_game:
                    self.screen.blit(self.bg_game, (0, 0))
                overlay = pygame.Surface((1000, 700), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 180))
                self.screen.blit(overlay, (0, 0))
                self._draw_centered(self.ui_font, "Congrats, you've hit 1,000 pts!", (255, 220, 50), 500, 280)
                self._draw_centered(self.small_font, "What would you like to do?", (200, 200, 200), 500, 345)
                self._draw_button("Continue in Fun Mode", btn_fun,  (30, 120, 30), (180, 255, 180))
                self._draw_button("Go back",              btn_back, (120, 30, 30), (255, 180, 180))

            elif self.state == "GAME_OVER":
                self.screen.fill((15, 10, 10))
                self._draw_centered(self.geez_font, self._strip(current_go_msg), (255, 60, 60), 500, 240)
                self._draw_centered(self.ui_font, f"Score: {self.score}", (255, 200, 100), 500, 360)
                self._draw_centered(self.small_font, "Press Enter or click to return to menu", (180, 180, 180), 500, 450)

            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()


if __name__ == "__main__":
    GameEngine().run()