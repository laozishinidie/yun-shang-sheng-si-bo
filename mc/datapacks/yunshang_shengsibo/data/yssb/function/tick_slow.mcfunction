# 每 0.5 秒中频状态维护
scoreboard players set #tick yssb_timer 0
scoreboard players add #slow_tick yssb_timer 1
scoreboard players add #pant_cd yssb_timer 1
scoreboard players add #hungry_cd yssb_timer 1
scoreboard players add #offline_cd yssb_timer 1
scoreboard players add #wander_cd yssb_timer 1
scoreboard players add #amb_cd yssb_timer 1
scoreboard players add #music_cd yssb_timer 1
scoreboard players add #species_cd yssb_timer 1
execute store result score #daytime yssb_timer run time query daytime

# 1. 宕机宠物强制躺平不动（每 0.5 秒锁速度与姿势）
execute as @e[tag=yssb_pet,tag=yssb_offline] run function yssb:pet/offline_enforce
execute as @e[tag=yssb_visitor,tag=yssb_offline] run function yssb:pet/offline_enforce

# 2. 宠物园边界守护与水生宠物补气（每 2 秒）
execute if score #slow_tick yssb_timer matches 4.. run function yssb:pet/boundary_keep

# 3. 高负载宠物喘气变慢循环（每 3 秒）
execute if score #pant_cd yssb_timer matches 6.. run function yssb:pet/high_load_pant

# 4. 流量高宠物喊饿循环（每 10 秒）
execute if score #hungry_cd yssb_timer matches 20.. run function yssb:pet/hungry_cry

# 5. 明确禁用遗传繁殖（每 2 秒清除求爱状态）
execute if score #slow_tick yssb_timer matches 4.. run function yssb:pet/anti_inlove_lock

# 计时器归零
execute if score #slow_tick yssb_timer matches 4.. run scoreboard players set #slow_tick yssb_timer 0
execute if score #pant_cd yssb_timer matches 6.. run scoreboard players set #pant_cd yssb_timer 0
execute if score #hungry_cd yssb_timer matches 20.. run scoreboard players set #hungry_cd yssb_timer 0
execute if score #offline_cd yssb_timer matches 4.. run function yssb:pet/offline_zzz
execute if score #offline_cd yssb_timer matches 4.. run scoreboard players set #offline_cd yssb_timer 0

# 6. 活园区走动（每 2 秒）：在线宠物窝棚内溜达/转头，高负载停下，夜晚回窝
execute if score #wander_cd yssb_timer matches 4.. as @e[tag=yssb_pet,tag=yssb_online] run function yssb:pet/wander_one
execute if score #wander_cd yssb_timer matches 4.. run scoreboard players set #wander_cd yssb_timer 0

# 7. 昼夜氛围粒子 + 访客迎宾 + 近距离交互提示（每 2 秒）
execute if score #amb_cd yssb_timer matches 4.. run function yssb:generated/park_ambience
execute if score #amb_cd yssb_timer matches 4.. as @a run function yssb:hint/nearby
execute if score #amb_cd yssb_timer matches 4.. as @a at @s if entity @e[tag=yssb_visitor,distance=..6] unless score @s yssb_greet matches 1.. run function yssb:visitor/greet
execute if score #amb_cd yssb_timer matches 4.. as @a at @s unless entity @e[tag=yssb_visitor,distance=..10] run scoreboard players set @s yssb_greet 0
execute if score #amb_cd yssb_timer matches 4.. run scoreboard players set #amb_cd yssb_timer 0

# 8. 访客账号绑定模式超时（60 秒，每 0.5 秒扣 1）
execute as @a[scores={yssb_bind_mode=1}] run scoreboard players remove @s yssb_bind_cd 1
execute as @a[scores={yssb_bind_mode=1,yssb_bind_cd=..0}] run function yssb:bind/timeout

# 9. 寻宝小游戏：玩家靠近目标宠物即命中；目标离开园区则结束本轮
execute if score #hunt_active yssb_hunt matches 1 run function yssb:generated/hunt_check

# 10. 品种原生叫声（每 12 秒，靠近玩家才响，频率克制）
execute if score #species_cd yssb_timer matches 24.. run function yssb:generated/species_ambient
execute if score #species_cd yssb_timer matches 24.. run scoreboard players set #species_cd yssb_timer 0

# 11. 昼夜背景音乐（每 60 秒播放一次，静音玩家自动跳过）
execute if score #music_cd yssb_timer matches 120.. run function yssb:ambience/music
execute if score #music_cd yssb_timer matches 120.. run scoreboard players set #music_cd yssb_timer 0
