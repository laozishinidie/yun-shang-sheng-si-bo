# 玩家在 3 格内找到目标宠物：结束本轮并发放宝藏
scoreboard players set #hunt_active yssb_hunt 0
scoreboard players add @s yssb_hunt_wins 1
give @s minecraft:emerald 1
playsound minecraft:entity.player.levelup master @a ~ ~ ~ 0.9 1.2
particle minecraft:firework ~ ~1.5 ~ 0.5 0.5 0.5 0.05 20 force
particle minecraft:happy_villager ~ ~1.2 ~ 0.4 0.4 0.4 0.02 10 force
tag @s add yssb_actor
execute as @a unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宝台] ","color":"gold"},{"selector":"@e[tag=yssb_actor,limit=1]","color":"yellow"},{"text":" 找到了本轮藏宝宠物，获得绿宝石 ×1（累计寻宝成功 ","color":"#bbf7d0"},{"score":{"name":"*","objective":"yssb_hunt_wins"},"color":"gold"},{"text":" 次）！","color":"#bbf7d0"}]
execute as @a if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Treasure Hunt] ","color":"gold"},{"selector":"@e[tag=yssb_actor,limit=1]","color":"yellow"},{"text":" found the treasure pet and won 1 emerald (wins ","color":"#bbf7d0"},{"score":{"name":"*","objective":"yssb_hunt_wins"},"color":"gold"},{"text":")!","color":"#bbf7d0"}]
tag @s remove yssb_actor
function yssb:generated/hunt_reveal
