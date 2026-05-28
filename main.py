import pygame
import math
import random
import os

#setup
pygame.init() 
width = 1000  
height = 700   
screen = pygame.display.set_mode((width, height))  
pygame.display.set_caption("nueva brawl")       
clock = pygame.time.Clock()#speed control

#the map is bigger than the window. camera follows the player around this world
world_width = 2000
world_height = 1400

#fonts
font_name = pygame.font.SysFont("arialblack", 16)
font_label = pygame.font.SysFont("arialblack", 11)
font_big = pygame.font.SysFont("arialblack", 60)
font_med = pygame.font.SysFont("arialblack", 28)
font_small = pygame.font.SysFont("arialblack", 20)

#color
background = (40, 45, 55)  
blue = (70, 130, 230) 
red = (220, 70, 70)   
yellow = (255, 220, 80)  
black = (20, 20, 25)  
darkred = (139, 0, 0)
green = (0, 255, 0)
white = (255, 255, 255)
grid = (55, 60, 72)



#if a file is missing it falls back to a colored square so the game still runs
images_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images") if "__file__" in globals() else "images"

characters = [
    {"name": "nita",   "file": "nita.png",   "accent": (255, 200, 90)}, {"name": "shelly", "file": "shelly.png", "accent": (255, 120, 60)}, {"name": "edgar",  "file": "edgar.png",  "accent": (200, 90, 220)},]

def load_sprite(fname):
    #look for the file inside the images folder and load it.
    #returns the image, or None if its not there (so we can fall back to a square)
    path = os.path.join(images_dir, fname)
    if fname and os.path.exists(path):
        try:
            return pygame.image.load(path).convert_alpha()
        except Exception:
            return None
    return None

#preload each character's sprite once at startup
for c in characters:
    c["sprite"] = load_sprite(c["file"])

bear_sprite = load_sprite("bear.png")

selected_index = 0  #which character the player picked

 
#settings
max_health = 7000
max_ammo = 3
reload_time = 90
heal_delay = 180 #frames after taking damage before healing starts (3 sec)
heal_amount = 15 #hp per frame once healing
brawler_size = 64 
half = brawler_size // 2# centering stuff

#bullets, each bullet needs: where it is (x, y) and which way it's moving (dx, dy)
#bullets in [x, y, dx, dy]
bullets = []
bears = [] #nita's bears that are currently alive
shockwaves = [] #expanding-circle effects when the super 
swings = [] #edgar's little blue swipe lines
bullet_speed = 10
bullets_per = 3
bullets_dmg = 583  #3 bullets per shot = ~1750 = 1/4 of max_health (7000)
bullet_spread = 0.15 #radians
bullet_range = 245 #pixels
npc_speed = 1.5
npc_shoot_range = 220 #how close an enemy needs to be before npc shoots
npc_retreat_range = 100 #if enemy is closer than this, back away
npc_fire_cooldown = 25 #frames between shots so they dont spam

#super stuff (nita = bear + blast, edgar = jump, shelly = big blast)
super_charge_needed = 4000 #how much damage you need to deal to fill the super
super_shockwave_radius = 160 #how far the aoe blast reaches
super_shockwave_dmg = 1500 #damage the blast does to enemies in range
bear_health = 4000 #the bear is a bit tankier than normal but not crazy
bear_speed = 2.2 #bear moves a little faster than the bots
bear_lifetime = 600 #frames the bear sticks around (10 sec at 60fps)

#edgar numbers
edgar_touch_dmg = 700 #damage edgar does each time he touches an enemy
edgar_touch_cd = 18 #frames between his hits so he doesnt melt people instantly
edgar_jump_dmg = 1500 #damage the jump does to enemies where he lands
edgar_jump_radius = 130 #how far the landing hit reaches

#shelly's super is basically nita's shockwave but bigger. added these later
shelly_super_radius = 260
shelly_super_dmg = 2600

#camera offset, gets recomputed each frame to center on the player
cam_x = 0
cam_y = 0

 
class Brawler:
    #base class for anyone who fights: the player and all the bots.
    #handles health, healing, taking damage, and drawing the body + bars + name
    def __init__(self,x,y,color,name="bot"):
        self.x = x #position in the world (not on screen)
        self.y =y 
        self.color = color #team color, blue or red
        self.size = brawler_size #square is brawler_size x brawler_size
        self.health = max_health
        self.heal_timer = 0 #counts up since last damage taken
        self.name = name #shows above their head
        self.sprite = None  #optional scaled image; if None we draw a colored square
    def take_damage(self, dmg):
        self.health -= dmg
        self.heal_timer = 0 #reset healing when hit
    def update_heal(self):
        #regen health but only if we havent been hit for a few seconds
        self.heal_timer += 1
        if self.heal_timer >= heal_delay and self.health > 0 and self.health < max_health:
            self.health += heal_amount
            if self.health > max_health:
                self.health = max_health #dont go over the cap
    def draw(self,screen):
        #convert world position to screen position using the camera
        sx = self.x - cam_x
        sy = self.y - cam_y
        #draw the body: the sprite image if we have one, otherwise a plain colored square
        rect = pygame.Rect(sx - half, sy - half, brawler_size, brawler_size)
        if self.sprite is not None:
            screen.blit(self.sprite, rect) #no outline, just the image
        else:
            pygame.draw.rect(screen, self.color, rect)
            pygame.draw.rect(screen, black, rect, 2)
        #draw the health bar (green chunk on a dark red background) sits just above the body
        bar_w = brawler_size
        bar_h = 5
        bar_y = sy - half - 10 #10px above the top of the square
        health_pct = self.health / max_health #0 to 1
        bg_rect = pygame.Rect(sx - bar_w//2, bar_y, bar_w, bar_h)
        fg_rect = pygame.Rect(sx - bar_w//2, bar_y, int(bar_w * health_pct), bar_h)
        pygame.draw.rect(screen, darkred, bg_rect) #empty part
        pygame.draw.rect(screen, green, fg_rect) #filled part
        pygame.draw.rect(screen, black, bg_rect, 1) #outline
        #draw the name above the head
        label = font_label.render(self.name, True, white)
        label_rect = label.get_rect(center=(sx, bar_y - 14))
        #little dark backing so the name is readable
        pad = pygame.Rect(label_rect.x - 3, label_rect.y - 1, label_rect.width + 6, label_rect.height + 2)
        pygame.draw.rect(screen, black, pad)
        screen.blit(label, label_rect)

class Bullet:
    #one little projectile stores where it is and which way its going
    #team is the color of whoever fired it so we know who it can hit
    #look_color and radius control how it looks (so nita's can be a big red circle)
    def __init__(self, x, y, angle, team, look_color=yellow, radius=5, dmg=None, owner=None):
        self.x = x
        self.y = y
        self.dx = math.cos(angle) * bullet_speed
        self.dy = math.sin(angle) * bullet_speed
        self.distance = 0
        self.team = team
        self.look_color = look_color
        self.radius = radius
        self.dmg = dmg if dmg is not None else bullets_dmg #default normal damage
        self.owner = owner #who fired thisso we can give them the stats

    def move(self):
        self.x += self.dx
        self.y += self.dy
        self.distance += bullet_speed

    def is_alive(self):
        #returns True if the bullet should still exist
        in_world = 0 < self.x < world_width and 0 < self.y < world_height
        in_range = self.distance < bullet_range
        return in_world and in_range

    def draw(self, screen):
        #draw as a circle in whatever color/size this bullet has
        cx = int(self.x - cam_x)
        cy = int(self.y - cam_y)
        pygame.draw.circle(screen, self.look_color, (cx, cy), self.radius)

class Player(Brawler):
    #the one you actually control with wasd + mouse
    def __init__(self,x,y,name="you"):
        super().__init__(x,y,blue,name) #call __init__ with blue character
        self.speed = 4
        if name == "edgar":
            self.speed = 6 #edgar is melee so he runs faster to catch people
        self.angle = 0
        self.ammo = max_ammo
        self.reload = 0
        self.super_charge = 0 #fills up as you deal damage, see super_charge_needed
        self.touch_cd = 0 #edgar only: cooldown between melee touches

    def add_super_charge(self, amount):
        #called whenever your bullets hit something
        self.super_charge += amount
        if self.super_charge > super_charge_needed:
            self.super_charge = super_charge_needed #cap it at full

    def super_ready(self):
        return self.super_charge >= super_charge_needed

    def edgar_melee(self, enemies):
        #edgar only: hit any enemy hes touching, on a short cooldown
        if self.touch_cd > 0:
            self.touch_cd -= 1
            return
        for e in enemies:
            if e.health <= 0:
                continue
            if math.hypot(e.x - self.x, e.y - self.y) < brawler_size: #close enough to swing
                dealt = min(edgar_touch_dmg, e.health)
                e.take_damage(edgar_touch_dmg)
                stats[self.name]["damage"] += dealt
                self.add_super_charge(dealt) #melee builds his super too
                if e.health <= 0:
                    stats[self.name]["kills"] += 1
                self.touch_cd = edgar_touch_cd
                break #one hit per swing

    def move(self,keys): #wasd
        if keys[pygame.K_w]:
            self.y -= self.speed
        if keys[pygame.K_s]:
            self.y += self.speed
        if keys[pygame.K_a]:
            self.x -= self.speed
        if keys[pygame.K_d]:
            self.x += self.speed 
        
        #stay inside the world (not the window)
        if self.x < self.size // 2:
            self.x = self.size // 2
        if self.x > world_width - self.size // 2:
            self.x = world_width - self.size // 2
        if self.y < self.size // 2:
            self.y = self.size // 2
        if self.y > world_height - self.size // 2:
            self.y = world_height - self.size // 2
        
    def aim(self, mouse_x, mouse_y):
        #mouse is in screen space, add the camera back to get world space
        self.angle = math.atan2((mouse_y + cam_y) - self.y, (mouse_x + cam_x) - self.x)
        
    def shoot(self,bullets):
        if self.name == "edgar":
            return #edgar is melee only, clicking does nothing
        if self.ammo <= 0:
            return #no ammo, cant shoot
        self.ammo -= 1

        if self.name == "nita":
            #nita shoots one single big red blob that hits as hard as a full burst
            bullets.append(Bullet(self.x, self.y, self.angle, self.color, red, 12, bullets_dmg * 3, self))
        else:
            #everyone else fires 3 small yellow bullets in a little fan
            for i in range(bullets_per):
                offset = (i - (bullets_per - 1) / 2) * bullet_spread
                bullet_angle = self.angle + offset
                bullets.append(Bullet(self.x, self.y, bullet_angle, self.color, owner=self))

    def update_reload(self):
        if self.ammo < max_ammo:
            self.reload += 1
            if self.reload >= reload_time:
                self.ammo += 1
                self.reload = 0

    def draw(self,screen):
        #draws everything on top of the player: body, aim line, ammo bar
        super().draw(screen) #call Brawler's draw (square + health bar + name)
        sx = self.x - cam_x
        sy = self.y - cam_y
        #aim line, length scales a bit with the body size
        line_len = half + 10
        line_end_x = sx + math.cos(self.angle) * line_len
        line_end_y = sy + math.sin(self.angle) * line_len
        pygame.draw.line(screen, black, (sx, sy), (line_end_x, line_end_y), 5)
 
        #ammo bar, sits just below the body so it doesnt cover the name/health
        slot_width = 14
        slot_height = 6
        slot_gap = 3
        total_slot = slot_width * max_ammo + (max_ammo - 1) * slot_gap
        bar_x = sx - total_slot // 2
        bar_y = sy + half + 4 #just under the bottom edge
 
        for i in range(max_ammo):
            slot_x = bar_x + i * (slot_width + slot_gap)
            slot_rect = pygame.Rect(slot_x, bar_y, slot_width, slot_height)
 
            if i < self.ammo:
                pygame.draw.rect(screen, yellow, slot_rect)
            else:
                pygame.draw.rect(screen, background, slot_rect)
 
            if i == self.ammo:
                fill_amount = self.reload / reload_time
                fill_width = int(slot_width * fill_amount)
                fill_rect = pygame.Rect(slot_x, bar_y, fill_width, slot_height)
                pygame.draw.rect(screen, yellow, fill_rect)
 
            pygame.draw.rect(screen, black, slot_rect, 1)

class NPC(Brawler):
    #teamates and enemies that chase the closest enemy and shoot
    def __init__(self, x, y, color, name="bot"):
        super().__init__(x, y, color, name)
        self.dx = 0 #current movement direction
        self.dy = 0
        self.timer = 0 #when this hits 0 they pick a new direction
        self.ammo = max_ammo
        self.reload = 0
        self.angle = 0 #way they're facing / aiming
        self.fire_cd = random.randint(0, npc_fire_cooldown) #stagger so they dont all fire on the same frame
        self.strafe_dir = random.choice([-1, 1]) #which way they like to circle
 
    def find_closest(self, targets):
        #loop through the list and return whoever is nearest and still alive
        closest = None
        closest_dist = 999999 #start huge so the first one always wins
        for t in targets:
            if t.health <= 0:
                continue #skip dead ones
            dist = math.hypot(t.x - self.x, t.y - self.y)
            if dist < closest_dist:
                closest_dist = dist
                closest = t
        return closest
 
    def move(self, targets):
        self.timer -= 1
        target = self.find_closest(targets)
 
        if target is not None:
            #face whoever is closest
            self.angle = math.atan2(target.y - self.y, target.x - self.x)
            dist = math.hypot(target.x - self.x, target.y - self.y)
 
            #pick a new movement direction when timer runs out
            if self.timer <= 0:
                if dist < npc_retreat_range:
                    #enemy too close, back up away from them
                    move_angle = self.angle + math.pi + random.uniform(-0.5, 0.5)
                elif self.ammo == 0:
                    #out of ammo, back off while reloading
                    move_angle = self.angle + math.pi + random.uniform(-0.7, 0.7)
                elif dist < npc_shoot_range and random.random() < 0.4:
                    #in shooting range, sometimes strafe sideways like a real fight
                    move_angle = self.angle + (math.pi / 2) * self.strafe_dir
                    if random.random() < 0.3:
                        self.strafe_dir = -self.strafe_dir #switch sides occasionally
                else:
                    #move toward them with a wobble
                    wobble = random.uniform(-0.4, 0.4)
                    move_angle = self.angle + wobble
                    
                self.dx = math.cos(move_angle) * npc_speed
                self.dy = math.sin(move_angle) * npc_speed
                self.timer = random.randint(20, 50)
        else:
            #no target, just stand still
            self.dx = 0
            self.dy = 0
 
        self.x += self.dx
        self.y += self.dy
 
        #clamp to the world and flip direction if we hit a wall
        if self.x < half:
            self.x = half
            self.dx = abs(self.dx)
            self.timer = 0 #force a re-pick next frame
        if self.x > world_width - half:
            self.x = world_width - half
            self.dx = -abs(self.dx)
            self.timer = 0
        if self.y < half:
            self.y = half
            self.dy = abs(self.dy)
            self.timer = 0
        if self.y > world_height - half:
            self.y = world_height - half
            self.dy = -abs(self.dy)
            self.timer = 0
 
    def shoot(self, bullets, targets):
        #cooldown ticks every frame so they cant spam
        if self.fire_cd > 0:
            self.fire_cd -= 1
            return
        #only shoot if there is a target in range
        target = self.find_closest(targets)
        if target is None:
            return #nobody to shoot at, skip
        dist = math.hypot(target.x - self.x, target.y - self.y)
        if dist > npc_shoot_range:
            return
        if self.ammo > 0:
            self.ammo -= 1
            self.fire_cd = npc_fire_cooldown
            for i in range(bullets_per):
                offset = (i - (bullets_per - 1) / 2) * bullet_spread
                bullet_angle = self.angle + offset
                bullets.append(Bullet(self.x, self.y, bullet_angle, self.color, owner=self))
 
    def update_reload(self):
        if self.ammo < max_ammo:
            self.reload += 1
            if self.reload >= reload_time:
                self.ammo += 1
                self.reload = 0


class Bear(NPC):
    #nita's super pet chases the nearest enemy and claws them up close.
    #it's basically an NPC but it melees instead of shooting and it expires.
    def __init__(self, x, y):
        super().__init__(x, y, blue, "bear") #always on your (blue) team
        self.health = bear_health
        self.life = bear_lifetime #frames left before it vanishes
        self.claw_cd = 0 #cooldown between swipes

    def update(self, targets):
        self.life -= 1 #tick down its lifespan
        target = self.find_closest(targets) #find_closest comes from NPC
        if target is None:
            return #no enemies left, just stand there

        #run straight at the closest enemy
        self.angle = math.atan2(target.y - self.y, target.x - self.x)
        self.x += math.cos(self.angle) * bear_speed
        self.y += math.sin(self.angle) * bear_speed

        #claw them if were basically touching (every 30 frames)
        if self.claw_cd > 0:
            self.claw_cd -= 1
        elif math.hypot(target.x - self.x, target.y - self.y) < brawler_size:
            target.take_damage(800)
            self.claw_cd = 30

    #reuse NPC's find_closest by copying the logic (bear isnt an NPC subclass)
    def find_closest(self, targets):
        closest = None
        closest_dist = 999999
        for t in targets:
            if t.health <= 0:
                continue
            d = math.hypot(t.x - self.x, t.y - self.y)
            if d < closest_dist:
                closest_dist = d
                closest = t
        return closest


rounds_to_win = 3
round_results = []  #stores blue or red for each finished round
current_round = 1
state = "select"   #"select", "playing", "round_over", "game_over"
round_over_timer = 0
round_over_delay = 120  #2 second pause showing who won the round

#stat tracking for the end screen
stats = {}  #name -> {"damage":, "kills":, "color":}

def reset_stats():
    #wipe all stats, called when starting a brand new match
    global stats
    stats = {}

def register_brawler(b):
    #give this brawler a stat line if they dont have one yet.
    #dont overwrite it between rounds so damage/kills add up over the whole match
    if b.name not in stats:
        stats[b.name] = {"damage": 0, "kills": 0, "color": b.color}


def scaled_sprite(char):
    #grab a character's sprite scaled to the in-game size, or None if missing
    if char["sprite"] is not None:
        return pygame.transform.smoothscale(char["sprite"], (brawler_size, brawler_size))
    return None


#the enemy team for the whole match. picked once so its the same every round.
enemy_lineup = []

def pick_enemy_lineup():
    #choose 3 random brawlers for the enemy team, but make sure at least 2 are different.
    #keep rolling until we dont get all 3 the same
    global enemy_lineup
    while True:
        picks = [random.choice(characters) for _ in range(3)]
        names = set(p["name"] for p in picks)
        if len(names) >= 2: #at least 2 different brawlers
            break
    enemy_lineup = picks


def make_round():
    #builds a fresh set of brawlers for a round and registers their stats.
    #the player uses whatever character you picked on the select screen
    chosen = characters[selected_index]
    p = Player(400, 700, chosen["name"])
    p.sprite = scaled_sprite(chosen)

    #two teammates on the blue (left) side
    tms = [NPC(400, 450, blue, "player2"), NPC(400, 950, blue, "player3")]

    #three enemies on the red side, using the lineup we locked in for this match
    enemy_spots = [(1600, 450), (1600, 700), (1600, 950)]
    ens = []
    for i, (ex, ey) in enumerate(enemy_spots):
        rc = enemy_lineup[i] #same brawler in this slot every round
        e = NPC(ex, ey, red, rc["name"] + f" ({i+1})") #number keeps the name unique
        e.sprite = scaled_sprite(rc)
        e.char_name = rc["name"] #remember which character it is
        ens.append(e)

    register_brawler(p)
    for n in tms + ens:
        register_brawler(n)
    return p, tms, ens


#build an initial round so the variables exist (select screen overwrites it on play)
pick_enemy_lineup()
reset_stats()
player, teammates, enemies = make_round()


def alive(group):
    #quick helper: return just the living members of a list
    return [b for b in group if b.health > 0]


def draw_super_hud():
    #the super button in the bottom-right corner.
    #dark while charging (with a yellow ring filling up), bright yellow with "F" when ready.
    #nita and edgar have supers, others dont so dont draw anything
    if player.name not in ("nita", "edgar", "shelly"):
        return

    cx = width - 70 #center of the circle
    cy = height - 70
    r = 42

    pct = player.super_charge / super_charge_needed #0 to 1
    if player.super_ready():
        #ready: solid yellow circle with a black F in the middle
        pygame.draw.circle(screen, yellow, (cx, cy), r)
        pygame.draw.circle(screen, black, (cx, cy), r, 4)
        f = font_med.render("F", True, black)
        screen.blit(f, f.get_rect(center=(cx, cy)))
    else:
        #charging: dark circle, with a yellow arc that fills up as you deal damage
        pygame.draw.circle(screen, (60, 60, 50), (cx, cy), r)
        #draw the progress as a series of arc segments (simple + works everywhere)
        if pct > 0:
            steps = int(pct * 40) #40 little wedges = full
            for i in range(steps):
                ang = -math.pi / 2 + (i / 40) * 2 * math.pi
                px = cx + math.cos(ang) * (r - 6)
                py = cy + math.sin(ang) * (r - 6)
                pygame.draw.circle(screen, yellow, (int(px), int(py)), 4)
        pygame.draw.circle(screen, (120, 120, 110), (cx, cy), r, 4)
        #faded F so you know what key it'll be
        f = font_med.render("F", True, (120, 120, 110))
        screen.blit(f, f.get_rect(center=(cx, cy)))


def draw_round_circles():
    #three circles top-center, white until a team wins that round then filled
    r = 18
    gap = 50
    total = gap * (rounds_to_win - 1)
    start_x = width // 2 - total // 2
    y = 35
    for i in range(rounds_to_win):
        cx = start_x + i * gap
        if i < len(round_results):
            fill = round_results[i]
        else:
            fill = white
        pygame.draw.circle(screen, fill, (cx, y), r)
        pygame.draw.circle(screen, black, (cx, y), r, 3)


def draw_world():
    #grid so the movement across the big map is visible
    screen.fill(background)
    step = 100
    start_gx = -(cam_x % step)
    start_gy = -(cam_y % step)
    x = start_gx
    while x < width:
        pygame.draw.line(screen, grid, (x, 0), (x, height))
        x += step
    y = start_gy
    while y < height:
        pygame.draw.line(screen, grid, (0, y), (width, y))
        y += step
    #world border
    bx = -cam_x
    by = -cam_y
    pygame.draw.rect(screen, black, (bx, by, world_width, world_height), 4)


def draw_end_screen(play_btn):
    screen.fill((25, 28, 38))
    #figure out who won overall
    blue_wins = round_results.count(blue)
    red_wins = round_results.count(red)
    if blue_wins > red_wins:
        title = "VICTORY"
        tcolor = blue
    else:
        title = "DEFEAT"
        tcolor = red
    title_surf = font_big.render(title, True, tcolor)
    screen.blit(title_surf, title_surf.get_rect(center=(width // 2, 70)))

    #two columns of stat cards, blue team and red team
    blue_team = [n for n, s in stats.items() if s["color"] == blue]
    red_team = [n for n, s in stats.items() if s["color"] == red]

    def draw_team(names, col_x, header, header_col):
        h = font_med.render(header, True, header_col)
        screen.blit(h, h.get_rect(center=(col_x, 150)))
        y = 200
        for nm in names:
            s = stats[nm]
            card = pygame.Rect(col_x - 180, y, 360, 70)
            pygame.draw.rect(screen, (40, 44, 56), card, border_radius=10)
            pygame.draw.rect(screen, s["color"], card, 3, border_radius=10)
            #color swatch
            pygame.draw.rect(screen, s["color"], (col_x - 165, y + 18, 34, 34))
            pygame.draw.rect(screen, black, (col_x - 165, y + 18, 34, 34), 2)
            nm_surf = font_small.render(nm, True, white)
            screen.blit(nm_surf, (col_x - 120, y + 12))
            stat_surf = font_name.render(f"DMG {s['damage']}   deaths {s['kills']}", True, (200, 205, 215))
            screen.blit(stat_surf, (col_x - 120, y + 40))
            y += 85

    draw_team(blue_team, width // 2 - 230, "TEAM BLUE", blue)
    draw_team(red_team, width // 2 + 230, "TEAM RED", red)

    #play again button bottom left
    pygame.draw.rect(screen, green, play_btn, border_radius=10)
    pygame.draw.rect(screen, black, play_btn, 3, border_radius=10)
    pa = font_small.render("PLAY AGAIN", True, black)
    screen.blit(pa, pa.get_rect(center=play_btn.center))


play_button = pygame.Rect(30, height - 80, 200, 55)

#the character select menu buttons and stuff
arrow_left = pygame.Rect(width // 2 - 260, height // 2 - 30, 60, 60)
arrow_right = pygame.Rect(width // 2 + 200, height // 2 - 30, 60, 60)
select_button = pygame.Rect(width // 2 - 130, height - 110, 260, 64)

def draw_select_screen():
    screen.fill((25, 28, 38))
    char = characters[selected_index]

    #title
    title = font_med.render("CHOOSE YOUR BRAWLER", True, white)
    screen.blit(title, title.get_rect(center=(width // 2, 60)))

    #name titles
    name_text = char["name"].upper()
    name_surf = font_big.render(name_text, True, char["accent"])
    name_rect = name_surf.get_rect(center=(width // 2, 150))
    screen.blit(name_surf, name_rect)
    brk = font_big.render(">", True, white)
    screen.blit(brk, brk.get_rect(midright=(name_rect.left - 25, 150)))
    brk2 = font_big.render("<", True, white)
    screen.blit(brk2, brk2.get_rect(midleft=(name_rect.right + 25, 150)))

    #preview box in the center
    box = pygame.Rect(width // 2 - 110, height // 2 - 110, 220, 220)
    pygame.draw.rect(screen, (40, 44, 56), box, border_radius=16)
    pygame.draw.rect(screen, char["accent"], box, 4, border_radius=16)
    if char["sprite"] is not None:
        preview = pygame.transform.smoothscale(char["sprite"], (200, 200))
        screen.blit(preview, preview.get_rect(center=box.center))
    else:
        #placeholder colored square until an image is dropped in
        ph = pygame.Rect(0, 0, 160, 160)
        ph.center = box.center
        pygame.draw.rect(screen, char["accent"], ph, border_radius=10)
        miss = font_small.render("no image", True, black)
        screen.blit(miss, miss.get_rect(center=box.center))

    #if its nita, show her bear in the corner of the preview too
    if char["name"] == "nita" and bear_sprite is not None:
        little_bear = pygame.transform.smoothscale(bear_sprite, (120, 120))
        screen.blit(little_bear, (box.right - 95, box.bottom - 95))

    #left / right arrows
    for r, sym in [(arrow_left, "<"), (arrow_right, ">")]:
        pygame.draw.rect(screen, (55, 60, 72), r, border_radius=10)
        pygame.draw.rect(screen, white, r, 3, border_radius=10)
        a = font_med.render(sym, True, white)
        screen.blit(a, a.get_rect(center=r.center))

    #dots showing which character index 
    dot_gap = 26
    total = dot_gap * (len(characters) - 1)
    dx = width // 2 - total // 2
    for i in range(len(characters)):
        c = char["accent"] if i == selected_index else (90, 95, 105)
        pygame.draw.circle(screen, c, (dx + i * dot_gap, height // 2 + 150), 7)

    #select & play button
    pygame.draw.rect(screen, green, select_button, border_radius=12)
    pygame.draw.rect(screen, black, select_button, 3, border_radius=12)
    sp = font_small.render("SELECT & PLAY", True, black)
    screen.blit(sp, sp.get_rect(center=select_button.center))


def start_new_game():
    #full reset and build the first round with the chosen character
    global round_results, current_round, bullets, bears, shockwaves, swings, player, teammates, enemies
    round_results = []
    current_round = 1
    bullets = []
    bears = []
    shockwaves = []
    swings = []
    pick_enemy_lineup() #lock in the enemy team for this whole match
    reset_stats()
    player, teammates, enemies = make_round()


def fire_super():
    #called when you press F
    if not player.super_ready():
        return #not charged yet
    player.super_charge = 0 #spend the whole meter

    if player.name == "nita":
        #spwan bearr!!
        for e in enemies:
            if e.health <= 0:
                continue
            if math.hypot(e.x - player.x, e.y - player.y) <= super_shockwave_radius:
                dealt = min(super_shockwave_dmg, e.health)
                e.take_damage(super_shockwave_dmg)
                stats[player.name]["damage"] += dealt
                if e.health <= 0:
                    stats[player.name]["kills"] += 1
        shockwaves.append({"x": player.x, "y": player.y, "r": 10}) #visual ring
        #spawn a bear next to nita that fights for your team
        b = Bear(player.x + 30, player.y)
        if bear_sprite is not None:
            b.sprite = pygame.transform.smoothscale(bear_sprite, (brawler_size, brawler_size))
        bears.append(b)

    elif player.name == "shelly":
        #shelly does the same blast as nita just way bigger and hits harder
        for e in enemies:
            if e.health <= 0:
                continue
            if math.hypot(e.x - player.x, e.y - player.y) <= shelly_super_radius:
                dealt = min(shelly_super_dmg, e.health)
                e.take_damage(shelly_super_dmg)
                stats[player.name]["damage"] += dealt
                if e.health <= 0:
                    stats[player.name]["kills"] += 1
        #make the ring a bit bigger to start so it looks beefier
        shockwaves.append({"x": player.x, "y": player.y, "r": 20})

    elif player.name == "edgar":
        #edgar
        target = None
        best = 999999
        for e in enemies:
            if e.health <= 0:
                continue
            d = math.hypot(e.x - player.x, e.y - player.y)
            if d < best:
                best = d
                target = e
        if target is None:
            return #no one to jump to
        #teleport right next to them 
        player.x = target.x
        player.y = target.y
        #smash everyone close to the landing spot
        for e in enemies:
            if e.health <= 0:
                continue
            if math.hypot(e.x - player.x, e.y - player.y) <= edgar_jump_radius:
                dealt = min(edgar_jump_dmg, e.health)
                e.take_damage(edgar_jump_dmg)
                stats[player.name]["damage"] += dealt
                if e.health <= 0:
                    stats[player.name]["kills"] += 1
        shockwaves.append({"x": player.x, "y": player.y, "r": 10}) #landing ring



#main loop
running = True
while running:
    # key presses and clicks
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False #clicked the X

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1: #left click
                if state == "select":
                    #clicking the arrows changes character, or hit play to start
                    if arrow_left.collidepoint(event.pos):
                        selected_index = (selected_index - 1) % len(characters) #wraps around
                    elif arrow_right.collidepoint(event.pos):
                        selected_index = (selected_index + 1) % len(characters)
                    elif select_button.collidepoint(event.pos):
                        start_new_game()
                        state = "playing"
                elif state == "playing":
                    if player.health > 0: #cant attack if youre dead
                        if player.name == "edgar":
                            #edgar swings show blue line
                            swings.append({"x": player.x, "y": player.y, "angle": player.angle, "life": 8})
                        else:
                            player.shoot(bullets)
                elif state == "game_over":
                    if play_button.collidepoint(event.pos):
                        #back to character select for another match
                        state = "select"

        #press F to use your super (only does something for nita + when charged)
        if event.type == pygame.KEYDOWN and state == "playing":
            if event.key == pygame.K_f and player.health > 0:
                fire_super()

        #arrow keys also flip characters on the select screen (and enter/space to start)
        if event.type == pygame.KEYDOWN and state == "select":
            if event.key == pygame.K_LEFT:
                selected_index = (selected_index - 1) % len(characters)
            elif event.key == pygame.K_RIGHT:
                selected_index = (selected_index + 1) % len(characters)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                start_new_game()
                state = "playing"

    #move everything
    if state == "playing":
        keys = pygame.key.get_pressed()
        if player.health > 0:
            #alive: normal control and camera follows the player
            player.move(keys)
            cam_x = player.x - width // 2
            cam_y = player.y - height // 2
            mouse_x, mouse_y = pygame.mouse.get_pos()
            player.aim(mouse_x, mouse_y)
            player.update_reload()
            player.update_heal()
            if player.name == "edgar":
                player.edgar_melee(enemies) #edgar damages whoever he touches
        else:
            #dead: spectate WASD pans the camera freely
            spectate_speed = 8
            if keys[pygame.K_w]: cam_y -= spectate_speed
            if keys[pygame.K_s]: cam_y += spectate_speed
            if keys[pygame.K_a]: cam_x -= spectate_speed
            if keys[pygame.K_d]: cam_x += spectate_speed

        #clamp the camera to the world either way
        if cam_x < 0: cam_x = 0
        if cam_y < 0: cam_y = 0
        if cam_x > world_width - width: cam_x = world_width - width
        if cam_y > world_height - height: cam_y = world_height - height
 
        #bots 
        for npc in teammates:
            if npc.health <= 0:
                continue #dead bots dont do anything
            npc.move(enemies)
            npc.update_reload()
            npc.update_heal()
            npc.shoot(bullets, enemies)
 
        #more bot stuff
        for npc in enemies:
            if npc.health <= 0:
                continue
            npc.move([player] + teammates)
            npc.update_reload()
            npc.update_heal()
            npc.shoot(bullets, [player] + teammates)
 
        #move every bullet forward
        for bullet in bullets:
            bullet.move()
 
        #now see if any bullet hit someone
        for bullet in bullets:
            #blue bullets hurt enemies, red bullets hurt you + your team
            if bullet.team == blue:
                possible_targets = enemies
            else:
                possible_targets = [player] + teammates
 
            for target in possible_targets:
                if target.health <= 0:
                    continue
                #simple square hitbox check
                if abs(bullet.x - target.x) < half and abs(bullet.y - target.y) < half:
                    dealt = min(bullet.dmg, target.health) #dont count overkill
                    target.take_damage(bullet.dmg)
                    #the bullet remembers who fired it, so just credit them
                    shooter = bullet.owner
                    if shooter is not None and shooter.name in stats:
                        stats[shooter.name]["damage"] += dealt
                        if target.health <= 0:
                            stats[shooter.name]["kills"] += 1 #count the ko
                    #if you fired it, build up your super
                    if shooter is player:
                        player.add_super_charge(dealt)
                    bullet.distance = 99999 #kill the bullet by maxing its distance
                    break
 
        #throw away bullets that went too far or flew off the map
        bullets = [b for b in bullets if b.is_alive()]

        #update nita's bears
        for b in bears:
            if b.health > 0:
                b.update(enemies)
        #drop bears that died or ran out of time
        bears = [b for b in bears if b.health > 0 and b.life > 0]

        #grow the shockwave rings and toss them once they get big
        for sw in shockwaves:
            sw["r"] += 12 #expand outward
        shockwaves = [sw for sw in shockwaves if sw["r"] < 320] #320 covers even shellys big one

        #edgar's swing lines
        for sw in swings:
            sw["x"] = player.x
            sw["y"] = player.y
            sw["angle"] = player.angle
            sw["life"] -= 1
        swings = [sw for sw in swings if sw["life"] > 0]

        #round ends when one whole team is wiped out.
        #blue team is you + your teammates and  red team is the enemies
        blue_alive = (player.health > 0) or len(alive(teammates)) > 0
        red_alive = len(alive(enemies)) > 0
        if not blue_alive or not red_alive:
            winner = blue if blue_alive else red #whoever still has someone standing
            round_results.append(winner)
            #if a team already has 2 wins they took the match (best of 3),
            #otherwise we just move on to the next round
            if round_results.count(blue) >= 2 or round_results.count(red) >= 2 or len(round_results) >= rounds_to_win:
                state = "round_over"
                round_over_timer = round_over_delay
                pending = "game_over" #show the end screen after the pause
            else:
                state = "round_over"
                round_over_timer = round_over_delay
                pending = "next_round" #start another round after the pause

    elif state == "round_over":
        #just counting down the little pause that shows who won
        round_over_timer -= 1
        if round_over_timer <= 0:
            if pending == "game_over":
                state = "game_over" #match is done, show stats
            else:
                #set up the next round
                saved_super = player.super_charge
                current_round += 1
                bullets = []
                bears = []
                shockwaves = []
                swings = []
                player, teammates, enemies = make_round()
                player.super_charge = saved_super #carry it over
                state = "playing"

    #draw the right screen depending on whats going on
    if state == "select":
        draw_select_screen()
    elif state in ("playing", "round_over"):
        #draw the map first then everyone on top of it
        draw_world()
        #shockwave rings go under the brawlers
        for sw in shockwaves:
            ring_x = int(sw["x"] - cam_x)
            ring_y = int(sw["y"] - cam_y)
            pygame.draw.circle(screen, yellow, (ring_x, ring_y), int(sw["r"]), 4)
        #draw the bears
        for b in bears:
            if b.health > 0:
                b.draw(screen)
        for t in teammates:
            if t.health > 0: #only draw living brawlers
                t.draw(screen)
        for e in enemies:
            if e.health > 0:
                e.draw(screen)
        if player.health > 0: #dead player just disappears
            player.draw(screen)
        for bullet in bullets:
            bullet.draw(screen)
        #edgar's blue swing lines drawn poking out from him
        for sw in swings:
            sx = sw["x"] - cam_x
            sy = sw["y"] - cam_y
            ex = sx + math.cos(sw["angle"]) * 55 #line reaches out about a brawler-length
            ey = sy + math.sin(sw["angle"]) * 55
            pygame.draw.line(screen, (90, 160, 255), (sx, sy), (ex, ey), 6)
        draw_round_circles() #the 3 round dots up top
        draw_super_hud() #the F super button in the corner

        #spectate banner if the player is dead but the round is still going
        if state == "playing" and player.health <= 0:
            spec = font_med.render("SPECTATING  -  WASD to look around", True, white)
            sbox = spec.get_rect(center=(width // 2, 80))
            sbg = pygame.Rect(sbox.x - 16, sbox.y - 8, sbox.width + 32, sbox.height + 16)
            pygame.draw.rect(screen, black, sbg, border_radius=8)
            screen.blit(spec, sbox)

        if state == "round_over":
            w = round_results[-1]
            txt = "BLUE WINS ROUND" if w == blue else "RED WINS ROUND"
            surf = font_med.render(txt, True, w)
            box = surf.get_rect(center=(width // 2, height // 2))
            bg = pygame.Rect(box.x - 20, box.y - 12, box.width + 40, box.height + 24)
            pygame.draw.rect(screen, black, bg, border_radius=8)
            screen.blit(surf, box)

    elif state == "game_over":
        draw_end_screen(play_button) #victory/defeat + stats

    pygame.display.flip() #push everything we drew to the screen
    clock.tick(60) #cap at 60 fps so it runs the same speed everywhere
    

pygame.quit() #clean up when the loop ends
