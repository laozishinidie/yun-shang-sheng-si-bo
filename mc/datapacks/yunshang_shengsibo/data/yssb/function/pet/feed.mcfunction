# 玩家手持食物右键喂食服务器宠物
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_feed 1
execute as @e[tag=yssb_pet_interact,limit=1,sort=nearest,distance=..6] run scoreboard players add @s yssb_pet_fed 1

# 生存/冒险模式下消耗 1 份食物，创造/旁观不消耗
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:pet_food 1

# 爱心与愉悦粒子 + 品种对应进食音效 + 短暂生命恢复
function yssb:generated/species_eat_sound
particle minecraft:heart ~ ~1.7 ~ 0.45 0.4 0.45 0.02 7 force
particle minecraft:happy_villager ~ ~1.5 ~ 0.4 0.35 0.4 0.02 6 force
effect give @e[tag=yssb_pet,limit=1,sort=nearest,distance=..4] minecraft:regeneration 3 0 true

execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[宠物园] ","color":"green"},{"text":"你给 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 喂了美味食物！（累计喂食 ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_feed"},"color":"gold"},{"text":" 次，数据仅存本地）","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Pet Garden] ","color":"green"},{"text":"You fed ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" some tasty food! (fed ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_feed"},"color":"gold"},{"text":" times, local only)","color":"#e2e8f0"}]
