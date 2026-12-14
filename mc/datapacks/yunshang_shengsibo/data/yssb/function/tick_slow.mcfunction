# 每 0.5 秒中频状态维护
scoreboard players set #tick yssb_timer 0
scoreboard players add #slow_tick yssb_timer 1
scoreboard players add #pant_cd yssb_timer 1
scoreboard players add #hungry_cd yssb_timer 1
scoreboard players add #offline_cd yssb_timer 1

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
