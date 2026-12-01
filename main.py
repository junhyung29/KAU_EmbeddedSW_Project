# 게임 뼈대 파일
import math
import time
import random
from PIL import Image, ImageDraw, ImageFont
from dungeon import make_floor, DIRS, TILE, COLS, ROWS, INFO_H, WALL_COLOR, FLOOR_COLOR, in_vision
from hw import Hardware, WIDTH, HEIGHT
from enemy import place_enemies, move_enemies, enemy_at, place_boss
from item import place_items, item_at


# 루프를 한 번 돌 때마다 쉬는 시간(초)
FRAME_DELAY = 0.05
ENEMY_DELAY = 0.12  
FUEL_MAX = 50
FUEL_PER_RADIUS = 10
LIGHT_FADE = 0.5  
START_FLOOR = 1
FINAL_FLOOR = 3
PLAYER_HP_MAX = 3
ENEMIES_PER_FLOOR = {1: 2, 2: 4, 3: 0}
FUEL_ITEMS_PER_FLOOR = 2
MAX_POTIONS_PER_FLOOR = 1
FUEL_PICKUP = 10
KILL_FUEL = 3
POTION_CARRY_MAX = 2
FLOOR_SCORE = 100
KILL_SCORE = 10
ESCAPE_SCORE = 300
HIGHSCORE_FILE = "highscore.txt"
FONT_FILE = "/usr/share/fonts/truetype/naver-d2coding/D2Coding-Ver1.3.2-20180524-all.ttc"
FONT_INDEX = 1   
SPRITE_NAMES = ["player", "normal", "boss", "fuel", "potion", "stairs"]

def load_sprites():
    sprites = {}
    for name in SPRITE_NAMES:
        sprites[name] = Image.open(f"assets/{name}.png")
    return sprites

SPRITES = load_sprites()

fonts = {}

def get_font(size):
    if size not in fonts:   
        fonts[size] = ImageFont.truetype(FONT_FILE, size, index=FONT_INDEX)
    return fonts[size]

def draw_text(draw, y, text, size, color):
    font = get_font(size)
    box = draw.textbbox((0, 0), text, font=font)
    x = (WIDTH - (box[2] - box[0])) // 2
    draw.text((x, y), text, font=font, fill=color)
    
def paste_big(image, name, y):
    big = SPRITES[name].resize((64, 64), Image.NEAREST)
    image.paste(big, ((WIDTH - 64) // 2, y), big)

def vision_radius(fuel):
    return math.ceil(fuel / FUEL_PER_RADIUS)

def calc_score(floor, kills, fuel, escaped):
    score = floor * FLOOR_SCORE + kills * KILL_SCORE
    if escaped:
        score += ESCAPE_SCORE + fuel
    return score

def load_highscore():
    try:
        with open(HIGHSCORE_FILE) as f:
            return int(f.read())
    except (FileNotFoundError, ValueError):
        return 0

def save_highscore(score):
    with open(HIGHSCORE_FILE, "w") as f:
        f.write(str(score))

def new_floor(floor):
    grid, pos = make_floor()
    enemies = place_enemies(grid, pos, ENEMIES_PER_FLOOR[floor])
    if floor == FINAL_FLOOR:
        enemies.append(place_boss(grid))
    potion_count = random.randint(0, MAX_POTIONS_PER_FLOOR)
    if floor == FINAL_FLOOR:
        potion_count = 1
    items = place_items(grid, pos, enemies, FUEL_ITEMS_PER_FLOOR, potion_count)
    return grid, pos, enemies, items

def draw_map(image, draw, grid, pos, radius):
    for row in range(ROWS):
        for col in range(COLS):
            if not in_vision(pos, (row, col), radius):
                continue
            x = col * TILE
            y = INFO_H + row * TILE
            if grid[row][col] == "#":
                color = WALL_COLOR
            else:
                color = FLOOR_COLOR
            dr, dc = row - pos[0], col - pos[1]
            shade = 1 - LIGHT_FADE * math.sqrt(dr * dr + dc * dc) / (radius + 0.5)
            red, green, blue = color
            color = (int(red * shade), int(green * shade), int(blue * shade))
            draw.rectangle((x, y, x + TILE - 1, y + TILE - 1), fill=color)
            
            if grid[row][col] == ">":
                image.paste(SPRITES["stairs"], (x, y), SPRITES["stairs"])
            
def draw_frame(pos, grid, fuel, floor, enemies, hp, items, potions, hurt):
    image = Image.new("RGB", (WIDTH, HEIGHT), "black")
    draw = ImageDraw.Draw(image)

    radius = vision_radius(fuel)
    draw_map(image, draw, grid, pos, radius)
 
    for item in items:
        if in_vision(pos, item["pos"], radius):
            ix, iy = item["pos"][1] * TILE, INFO_H + item["pos"][0] * TILE
            sprite = SPRITES[item["kind"]]
            image.paste(sprite, (ix, iy), sprite)

    for e in enemies:
        if in_vision(pos, e["pos"], radius):
            ex, ey = e["pos"][1] * TILE, INFO_H + e["pos"][0] * TILE
            sprite = SPRITES[e["kind"]]
            image.paste(sprite, (ex, ey), sprite)

    x, y = pos[1] * TILE, INFO_H + pos[0] * TILE
    image.paste(SPRITES["player"], (x, y), SPRITES["player"])
    
    if hurt and int(time.time() * 4) % 2 == 0:
        draw.rectangle((x, y, x + TILE - 1, y + TILE - 1), outline="red", width=2)

    # 정보창은 y=0~31 안에 들어와야 한다
    draw.text((4, 4), f"The Last Torch  hp: {hp}/{PLAYER_HP_MAX}", fill="white")
    draw.text((4, 18), f"floor: {floor}  fuel: {fuel}/{FUEL_MAX} potion: {potions}", fill="yellow")

    return image

def draw_title(best):
    image = Image.new("RGB", (WIDTH, HEIGHT), "black")
    draw = ImageDraw.Draw(image)
    draw_text(draw, 18, "THE LAST", 20, (255, 200, 60))
    draw_text(draw, 40, "TORCH", 40, (255, 140, 0))
    draw.ellipse((80, 92, 160, 172), fill=(45, 25, 10))
    paste_big(image, "player", 100)
    draw_text(draw, 182, f"best: {best}", 14, "white")
    if int(time.time() * 4) % 2 == 0:
        draw_text(draw, 202, "A: start", 14, (255, 230, 90))
    draw_text(draw, 222, "A: potion/wait  B: pause", 10, (150, 150, 150))
    return image

def draw_pause():
    image = Image.new("RGB", (WIDTH, HEIGHT), "black")
    draw = ImageDraw.Draw(image)
    draw_text(draw, 90, "PAUSED", 32, "white")
    draw_text(draw, 140, "B: resume", 14, (255, 230, 90))
    return image

def draw_end(escaped, score, best, new_record):
    image = Image.new("RGB", (WIDTH, HEIGHT), "black")
    draw = ImageDraw.Draw(image)
    title, color, picture = "GAME OVER", (220, 50, 40), "normal"
    if escaped:
        title, color, picture = "ESCAPED!", (80, 200, 120), "player"
    draw_text(draw, 24, title, 32, color)
    paste_big(image, picture, 72)
    draw_text(draw, 150, f"score: {score}", 18, "white")
    if new_record:
        draw_text(draw, 176, "NEW RECORD!", 18, (255, 230, 90))
    else:
        draw_text(draw, 176, f"best: {best}", 14, (150, 150, 150))
    draw_text(draw, 210, "A: title", 14, (255, 230, 90))
    return image

def main():
    hw = Hardware()
    prev = None  # 지난 프레임에 고른 행동 (방향, A, B / None = 아무것도 안 누름)
    fuel = FUEL_MAX
    hp = PLAYER_HP_MAX
    floor = START_FLOOR
    potions = 0
    kills = 0
    hurt = False
    best = load_highscore()
    state = "title"
    grid, pos, enemies, items = new_floor(floor)    
    try:
        while True:
            # 눌려 있는 버튼 이름을 모은다
            pressed_names = []
            for name in hw.buttons:
                if hw.pressed(name):
                    pressed_names.append(name)

            action = None
            for direction in DIRS:
                if direction in pressed_names:
                    action = direction
                    break   
            if not action and "A" in pressed_names:
                action = "A"
            if not action and "B" in pressed_names:
                action = "B"
            
            
            if state == "title":
                if action == "A" and not prev:
                    state = "play"
            elif state == "pause":
                if action == "B" and not prev:
                    state = "play"
            elif state == "play":    
                turn_used = False
                if action == "B" and not prev:
                    state = "pause"
                elif action == "A" and not prev:
                    if potions > 0 and hp < PLAYER_HP_MAX:
                        potions -= 1
                        hp += 1
                    turn_used = True
                elif action and not prev:
                    r, c = pos[0] + DIRS[action][0], pos[1] + DIRS[action][1]
                    if grid[r][c] != "#":
                        target = enemy_at((r, c), enemies)
                        if target:
                            target["hp"] -= 1
                            if target["hp"] <= 0:
                                enemies.remove(target)
                                kills += 1
                                fuel = min(fuel + KILL_FUEL, FUEL_MAX)  
                        else:
                            pos = (r, c)
                        turn_used = True
                if turn_used:
                    hurt = False
                    if fuel > 0:
                        fuel -= 1
                        
                    item = item_at(pos, items)
                    if item:
                        if item["kind"] == "fuel":
                            fuel = min(fuel + FUEL_PICKUP, FUEL_MAX)
                            items.remove(item)
                        elif potions < POTION_CARRY_MAX:
                            potions += 1
                            items.remove(item)    
                            
                    boss_alive = False
                    for e in enemies:
                        if e["kind"] == "boss":
                            boss_alive = True
                    on_stairs = grid[pos[0]][pos[1]] == ">"
                    if on_stairs and floor == FINAL_FLOOR and not boss_alive:
                        state = "clear"
                    elif fuel == 0:
                        state = "over"
                    elif on_stairs and floor < FINAL_FLOOR:
                        floor += 1
                        grid, pos, enemies, items = new_floor(floor)
                    else:
                        hw.show(draw_frame(pos, grid, fuel, floor, enemies, hp, items, potions, hurt))
                        time.sleep(ENEMY_DELAY)
                        damage = move_enemies(grid, pos, enemies, vision_radius(fuel))
                        hp = max(0, hp - damage)
                        hurt = damage > 0
                        if hp == 0:
                            state = "over"  
                            
                    if state == "over" or state == "clear":
                        score = calc_score(floor, kills, fuel, state == "clear")
                        new_record = score > best
                        if new_record:
                            best = score
                            save_highscore(best)
                            
            elif state == "over" or state == "clear":
                if action == "A" and not prev:
                    fuel = FUEL_MAX
                    hp = PLAYER_HP_MAX
                    potions = 0
                    kills = 0
                    hurt = False
                    floor = START_FLOOR
                    grid, pos, enemies, items = new_floor(floor)
                    state = "title"            
            prev = action

            if state == "title":
                image = draw_title(best)
            elif state == "pause":
                image = draw_pause()
            elif state == "over" or state == "clear":
                image = draw_end(state == "clear", score, best, new_record)              
            else:
                image = draw_frame(pos, grid, fuel, floor, enemies, hp, items, potions, hurt)
                
            hw.show(image)

            time.sleep(FRAME_DELAY)
    except KeyboardInterrupt:
        # Ctrl+C로 끝낸 경우. 에러가 아니므로 조용히 넘어간다.
        pass
    finally:
        # 정상 종료든 에러든 화면을 정리한다.
        hw.cleanup()


if __name__ == "__main__":
    main()