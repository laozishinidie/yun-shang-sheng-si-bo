# 玩家空手右键摸摸服务器宠物
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_pat 1
playsound minecraft:entity.cat.purreow neutral @a[distance=..16] ~ ~1.2 ~ 0.75 1.1
particle minecraft:heart ~ ~1.7 ~ 0.4 0.35 0.4 0.02 5 force
tellraw @s [{"text":"[宠物园] ","color":"green"},{"text":"你轻轻摸了摸 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 的头，心跳稳定！（累计抚摸 ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_pat"},"color":"gold"},{"text":" 次）","color":"#e2e8f0"}]
