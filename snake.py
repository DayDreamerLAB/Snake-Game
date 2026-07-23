import pygame, random, math, os, sys

# ----------------------------------------------------
# 1. 基础初始化与配置
# ----------------------------------------------------
pygame.init()
pygame.font.init()

W, H = 800, 600
CELL = 25  # 格子大小 (32x24)
GRID_W, GRID_H = W // CELL, H // CELL

screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Cyberpunk Snake - 赛博贪吃蛇")
clock = pygame.time.Clock()

# 字体加载
try:
    font_main = pygame.font.SysFont("segoeui, arial", 20, bold=True)
    font_large = pygame.font.SysFont("segoeui, arial", 52, bold=True)
    font_small = pygame.font.SysFont("segoeui, arial", 16)
except:
    font_main = pygame.font.Font(None, 24)
    font_large = pygame.font.Font(None, 60)
    font_small = pygame.font.Font(None, 18)

# 颜色定义 (Catppuccin / Cyberpunk 配色)
COLOR_BG = (15, 15, 26)
COLOR_GRID = (25, 27, 42)
COLOR_HEAD = (0, 255, 180)
COLOR_TAIL = (170, 50, 255)
COLOR_TEXT = (220, 230, 245)

FOOD_TYPES = {
    'normal': {'color': (255, 75, 110), 'pts': 10, 'glow': (255, 75, 110, 80)},
    'gold':   {'color': (255, 215, 0),   'pts': 30, 'glow': (255, 215, 0, 100)},
    'slow':   {'color': (0, 200, 255),   'pts': 15, 'glow': (0, 200, 255, 90)}
}

# ----------------------------------------------------
# 2. 加载图片 (jim.png / image(3).png)
# ----------------------------------------------------
jim_img = None
logo_path = "jim.png" if os.path.exists("jim.png") else ("image(3).png" if os.path.exists("image(3).png") else None)

if logo_path:
    try:
        raw_img = pygame.image.load(logo_path).convert_alpha()
        s = 80 / max(raw_img.get_width(), raw_img.get_height())
        jim_img = pygame.transform.smoothscale(raw_img, (int(raw_img.get_width() * s), int(raw_img.get_height() * s)))
    except Exception as e:
        jim_img = None

# ----------------------------------------------------
# 3. 特效辅助类 (粒子、飘字、震动)
# ----------------------------------------------------
class Particle:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        angle = random.uniform(0, math.pi * 2)
        speed = random.uniform(2, 7)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.color = color
        self.radius = random.uniform(3, 6)
        self.life = 1.0
        self.decay = random.uniform(0.03, 0.06)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.92
        self.vy *= 0.92
        self.life -= self.decay

    def draw(self, surface, offset=(0, 0)):
        if self.life > 0:
            r = max(1, int(self.radius * self.life))
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color, int(255 * self.life)), (r, r), r)
            surface.blit(s, (self.x - r + offset[0], self.y - r + offset[1]))

class FloatingText:
    def __init__(self, text, x, y, color):
        self.text = text
        self.x, self.y = x, y
        self.color = color
        self.life = 1.0

    def update(self):
        self.y -= 1.2
        self.life -= 0.025

    def draw(self, surface, offset=(0, 0)):
        if self.life > 0:
            surf = font_main.render(self.text, True, self.color)
            surf.set_alpha(int(255 * self.life))
            rect = surf.get_rect(center=(self.x + offset[0], self.y + offset[1]))
            surface.blit(surf, rect)

# ----------------------------------------------------
# 4. 游戏全局状态与重置
# ----------------------------------------------------
snake = []
direction = (1, 0)
next_direction = (1, 0)
score = 0
high_score = 0
combo = 0
last_eat_time = 0

normal_food = (0, 0)
special_food = None  # {'pos': (x,y), 'type': 'gold'/'slow', 'timer': ms}

particles = []
floating_texts = []
shake_time = 0

game_over = False
game_paused = False

base_speed = 115  # 移动间隔毫秒 (越小越快)
last_move_time = 0
slow_effect_timer = 0

def spawn_normal_food():
    global normal_food
    while True:
        pos = (random.randint(0, GRID_W - 1), random.randint(0, GRID_H - 1))
        if pos not in snake and (not special_food or pos != special_food['pos']):
            normal_food = pos
            break

def spawn_special_food():
    global special_food
    if random.random() < 0.35 and not special_food:  # 35% 概率生成特殊食物
        ftype = random.choice(['gold', 'slow'])
        while True:
            pos = (random.randint(0, GRID_W - 1), random.randint(0, GRID_H - 1))
            if pos not in snake and pos != normal_food:
                special_food = {'pos': pos, 'type': ftype, 'timer': pygame.time.get_ticks() + 6000}
                break

def trigger_shake(duration_frames=10):
    global shake_time
    shake_time = duration_frames

def create_explosion(cx, cy, color, count=18):
    for _ in range(count):
        particles.append(Particle(cx, cy, color))

def reset_game():
    global snake, direction, next_direction, score, combo, game_over
    global special_food, particles, floating_texts, base_speed, slow_effect_timer
    snake = [(GRID_W // 2, GRID_H // 2), (GRID_W // 2 - 1, GRID_H // 2), (GRID_W // 2 - 2, GRID_H // 2)]
    direction = (1, 0)
    next_direction = (1, 0)
    score = 0
    combo = 0
    game_over = False
    special_food = None
    particles.clear()
    floating_texts.clear()
    base_speed = 115
    slow_effect_timer = 0
    spawn_normal_food()

reset_game()

# ----------------------------------------------------
# 5. 主游戏循环 (60 FPS 丝滑动画)
# ----------------------------------------------------
while True:
    current_time = pygame.time.get_ticks()

    # --- A. 事件处理 ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                pygame.quit()
                sys.exit()

            if event.key == pygame.K_SPACE and not game_over:
                game_paused = not game_paused

            if event.key == pygame.K_r and game_over:
                reset_game()

            if not game_paused and not game_over:
                nd = next_direction
                if event.key in (pygame.K_UP, pygame.K_w) and direction != (0, 1):
                    nd = (0, -1)
                elif event.key in (pygame.K_DOWN, pygame.K_s) and direction != (0, -1):
                    nd = (0, 1)
                elif event.key in (pygame.K_LEFT, pygame.K_a) and direction != (1, 0):
                    nd = (-1, 0)
                elif event.key in (pygame.K_RIGHT, pygame.K_d) and direction != (-1, 0):
                    nd = (1, 0)
                next_direction = nd

    # --- B. 逻辑更新 (分步定时触发蛇移动) ---
    if not game_over and not game_paused:
        # 计算当前运行速度 (受减速道具和得分加速影响)
        current_speed = base_speed + (40 if current_time < slow_effect_timer else 0)
        current_speed = max(60, current_speed - (score // 50) * 4)

        if current_time - last_move_time > current_speed:
            last_move_time = current_time
            direction = next_direction

            hx, hy = snake[0]
            # 穿墙检测 (Wrap-around)
            nx = (hx + direction[0]) % GRID_W
            ny = (hy + direction[1]) % GRID_H
            new_head = (nx, ny)

            # 撞到自身检测
            if new_head in snake:
                game_over = True
                trigger_shake(20)
                if score > high_score:
                    high_score = score
                create_explosion(hx * CELL + CELL // 2, hy * CELL + CELL // 2, (255, 80, 80), 30)
            else:
                snake.insert(0, new_head)
                eaten = False

                # 检查吃到普通食物
                if new_head == normal_food:
                    eaten = True
                    # Combo 计算 (2.5 秒内连续吃到加 Combo)
                    if current_time - last_eat_time < 2500:
                        combo += 1
                    else:
                        combo = 1
                    last_eat_time = current_time

                    pts = FOOD_TYPES['normal']['pts'] * combo
                    score += pts

                    cx, cy = nx * CELL + CELL // 2, ny * CELL + CELL // 2
                    create_explosion(cx, cy, FOOD_TYPES['normal']['color'])
                    floating_texts.append(FloatingText(f"+{pts}" + (f" x{combo}!" if combo > 1 else ""), cx, cy, FOOD_TYPES['normal']['color']))

                    spawn_normal_food()
                    spawn_special_food()
                    trigger_shake(4)

                # 检查吃到特殊食物
                elif special_food and new_head == special_food['pos']:
                    eaten = True
                    stype = special_food['type']
                    pts = FOOD_TYPES[stype]['pts']
                    score += pts

                    cx, cy = nx * CELL + CELL // 2, ny * CELL + CELL // 2
                    create_explosion(cx, cy, FOOD_TYPES[stype]['color'], 25)

                    if stype == 'slow':
                        slow_effect_timer = current_time + 5000  # 减速 5 秒
                        floating_texts.append(FloatingText("SLOW DOWN! +15", cx, cy, FOOD_TYPES['slow']['color']))
                    else:
                        floating_texts.append(FloatingText(f"GOLDEN! +{pts}", cx, cy, FOOD_TYPES['gold']['color']))

                    special_food = None
                    trigger_shake(7)

                if not eaten:
                    snake.pop()

        # 特殊食物倒计时清理
        if special_food and current_time > special_food['timer']:
            special_food = None

    # --- C. 画面渲染 ---
    # 计算震动偏移
    offset_x = random.randint(-4, 4) if shake_time > 0 else 0
    offset_y = random.randint(-4, 4) if shake_time > 0 else 0
    if shake_time > 0: shake_time -= 1

    screen.fill(COLOR_BG)

    # 1. 绘制背景科技感风格网格
    for x in range(0, W, CELL):
        pygame.draw.line(screen, COLOR_GRID, (x + offset_x, offset_y), (x + offset_x, H + offset_y))
    for y in range(0, H, CELL):
        pygame.draw.line(screen, COLOR_GRID, (offset_x, y + offset_y), (W + offset_x, y + offset_y))

    # 2. 绘制食物与呼吸光晕
    pulse = (math.sin(current_time * 0.008) + 1) / 2  # 0~1 的呼吸变化

    # 普通食物
    fx, fy = normal_food[0] * CELL + CELL // 2 + offset_x, normal_food[1] * CELL + CELL // 2 + offset_y
    glow_radius = int(CELL * (0.8 + pulse * 0.3))
    glow_surf = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(glow_surf, FOOD_TYPES['normal']['glow'], (glow_radius, glow_radius), glow_radius)
    screen.blit(glow_surf, (fx - glow_radius, fy - glow_radius), special_flags=pygame.BLEND_ADD)
    pygame.draw.rect(screen, FOOD_TYPES['normal']['color'], (normal_food[0] * CELL + 3 + offset_x, normal_food[1] * CELL + 3 + offset_y, CELL - 6, CELL - 6), border_radius=6)

    # 特殊食物
    if special_food:
        sp = special_food['pos']
        stype = special_food['type']
        sx, sy = sp[0] * CELL + CELL // 2 + offset_x, sp[1] * CELL + CELL // 2 + offset_y
        sglow_radius = int(CELL * (1.0 + pulse * 0.4))
        sglow_surf = pygame.Surface((sglow_radius * 2, sglow_radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(sglow_surf, FOOD_TYPES[stype]['glow'], (sglow_radius, sglow_radius), sglow_radius)
        screen.blit(sglow_surf, (sx - sglow_radius, sy - sglow_radius), special_flags=pygame.BLEND_ADD)
        pygame.draw.rect(screen, FOOD_TYPES[stype]['color'], (sp[0] * CELL + 2 + offset_x, sp[1] * CELL + 2 + offset_y, CELL - 4, CELL - 4), border_radius=8)

    # 3. 绘制渐变色蛇身
    for i, seg in enumerate(snake):
        t = i / max(1, len(snake) - 1)
        # 颜色内插计算 (Head: 亮绿 -> Tail: 靓紫)
        r = int(COLOR_HEAD[0] * (1 - t) + COLOR_TAIL[0] * t)
        g = int(COLOR_HEAD[1] * (1 - t) + COLOR_TAIL[1] * t)
        b = int(COLOR_HEAD[2] * (1 - t) + COLOR_TAIL[2] * t)

        sx, sy = seg[0] * CELL + offset_x, seg[1] * CELL + offset_y
        pygame.draw.rect(screen, (r, g, b), (sx + 1, sy + 1, CELL - 2, CELL - 2), border_radius=6)

        # 给蛇头绘制小眼睛
        if i == 0:
            eye_color = (15, 15, 26)
            eye_r = 3
            cx, cy = sx + CELL // 2, sy + CELL // 2
            dx, dy = direction
            # 垂直于方向算出两只眼睛的位置
            ex1 = cx + dx * 6 + dy * 5
            ey1 = cy + dy * 6 + dx * 5
            ex2 = cx + dx * 6 - dy * 5
            ey2 = cy + dy * 6 - dx * 5
            pygame.draw.circle(screen, eye_color, (ex1, ey1), eye_r)
            pygame.draw.circle(screen, eye_color, (ex2, ey2), eye_r)

    # 4. 更新与绘制粒子 & 飘字
    for p in particles[:]:
        p.update()
        p.draw(screen, (offset_x, offset_y))
        if p.life <= 0: particles.remove(p)

    for ft in floating_texts[:]:
        ft.update()
        ft.draw(screen, (offset_x, offset_y))
        if ft.life <= 0: floating_texts.remove(ft)

    # 5. UI 界面与顶部 HUD
    # 分数显示
    screen.blit(font_main.render(f"SCORE: {score}", True, COLOR_TEXT), (20 + offset_x, 15 + offset_y))
    screen.blit(font_small.render(f"BEST: {max(score, high_score)}", True, (140, 150, 170)), (20 + offset_x, 42 + offset_y))

    # 右上角 JIM LOGO (带卡片圆角背景与浮动微动效)
    if jim_img:
        float_y = math.sin(current_time * 0.003) * 3
        card_w, card_h = jim_img.get_width() + 16, jim_img.get_height() + 12
        card_x = W - card_w - 15 + offset_x
        card_y = 12 + float_y + offset_y

        card_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        card_surf.fill((30, 35, 50, 180))
        pygame.draw.rect(card_surf, (80, 90, 120, 100), card_surf.get_rect(), width=1, border_radius=10)
        screen.blit(card_surf, (card_x, card_y))
        screen.blit(jim_img, (card_x + 8, card_y + 6))

    # 减速BUFF指示器
    if current_time < slow_effect_timer:
        screen.blit(font_small.render("❄️ SLOW MOTION ACTIVE", True, FOOD_TYPES['slow']['color']), (20 + offset_x, 65 + offset_y))

    # 6. Game Over 蒙版与卡片
    if game_over:
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((10, 10, 18, 200))
        screen.blit(overlay, (0, 0))

        go_title = font_large.render("GAME OVER", True, (255, 85, 110))
        go_rect = go_title.get_rect(center=(W // 2, H // 2 - 40))
        screen.blit(go_title, go_rect)

        sub_text = font_main.render(f"Final Score: {score}   |   Best: {high_score}", True, COLOR_TEXT)
        screen.blit(sub_text, sub_text.get_rect(center=(W // 2, H // 2 + 15)))

        tip_text = font_small.render("Press 'R' to Restart   |   Press 'ESC' to Quit", True, (150, 160, 180))
        screen.blit(tip_text, tip_text.get_rect(center=(W // 2, H // 2 + 55)))

    # 7. 暂停界面
    if game_paused and not game_over:
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((10, 10, 18, 140))
        screen.blit(overlay, (0, 0))
        pause_title = font_large.render("PAUSED", True, COLOR_TEXT)
        screen.blit(pause_title, pause_title.get_rect(center=(W // 2, H // 2)))

    pygame.display.flip()
    clock.tick(60)  # 保持 60 FPS 渲染