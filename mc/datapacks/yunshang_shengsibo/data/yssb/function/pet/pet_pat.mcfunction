# 玩家空手右键摸摸服务器宠物（品种对应叫声 + 爱心粒子 + 双语提示）
scoreboard players set @s yssb_tmp 1
scoreboard players add @s yssb_pat 1
function yssb:generated/species_pat_sound
particle minecraft:heart ~ ~1.7 ~ 0.4 0.35 0.4 0.02 5 force
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[宠物园] ","color":"green"},{"text":"你轻轻摸了摸 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 的头，心跳稳定！（累计抚摸 ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_pat"},"color":"gold"},{"text":" 次）","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Pet Garden] ","color":"green"},{"text":"You gently petted ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_pet,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":"'s head, heartbeat steady! (pets ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_pat"},"color":"gold"},{"text":" times)","color":"#e2e8f0"}]
