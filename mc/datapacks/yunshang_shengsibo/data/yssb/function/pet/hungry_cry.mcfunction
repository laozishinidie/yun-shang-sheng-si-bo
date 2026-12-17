# 流量高：生物定时喊饿，提醒玩家右键喂食
scoreboard players set #hungry_cd yssb_timer 0
execute as @e[tag=yssb_pet,tag=yssb_hungry,tag=!yssb_offline] at @s run playsound minecraft:entity.wolf.whine neutral @a[distance=..24] ~ ~1.2 ~ 0.65 1.1
execute as @e[tag=yssb_pet,tag=yssb_hungry,tag=!yssb_offline] at @s run particle minecraft:splash ~ ~1.5 ~ 0.25 0.2 0.25 0.02 3 force
execute as @e[tag=yssb_pet,tag=yssb_hungry,tag=!yssb_offline] at @s as @a[distance=..24] unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[宠物园] ","color":"yellow"},{"text":"有服务器宠物流量快吃光啦，正饿得咕咕叫！手持食物右键它即可喂食。","color":"#fde68a"}]
execute as @e[tag=yssb_pet,tag=yssb_hungry,tag=!yssb_offline] at @s as @a[distance=..24] if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Pet Garden] ","color":"yellow"},{"text":"A server pet is starving! Right-click with food to feed it.","color":"#fde68a"}]
