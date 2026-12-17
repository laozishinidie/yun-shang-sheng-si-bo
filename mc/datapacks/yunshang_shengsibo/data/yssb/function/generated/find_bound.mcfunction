# 由 mc_bridge 自动生成：按账号绑定分数定位宠物/访客
execute if score @s yssb_bind matches 1 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"东京高负载狐","color":"aqua","bold":true},{"text":"（宠物园窝位 x=0 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 1 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"东京高负载狐","color":"aqua","bold":true},{"text":" (pet garden slot x=0 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 1 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 1 as @e[tag=yssb_pet,tag=yssb_pet_0,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 1 as @e[tag=yssb_pet,tag=yssb_pet_0,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 1 as @e[tag=yssb_pet,tag=yssb_pet_0,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 2 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"新加坡胖墩熊猫","color":"aqua","bold":true},{"text":"（宠物园窝位 x=8 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 2 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"新加坡胖墩熊猫","color":"aqua","bold":true},{"text":" (pet garden slot x=8 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 2 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 2 as @e[tag=yssb_pet,tag=yssb_pet_1,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 2 as @e[tag=yssb_pet,tag=yssb_pet_1,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 2 as @e[tag=yssb_pet,tag=yssb_pet_1,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 3 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"美西瘦高大鹰","color":"aqua","bold":true},{"text":"（宠物园窝位 x=16 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 3 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"美西瘦高大鹰","color":"aqua","bold":true},{"text":" (pet garden slot x=16 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 3 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 3 as @e[tag=yssb_pet,tag=yssb_pet_2,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 3 as @e[tag=yssb_pet,tag=yssb_pet_2,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 3 as @e[tag=yssb_pet,tag=yssb_pet_2,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 4 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"临终三日老牛","color":"aqua","bold":true},{"text":"（宠物园窝位 x=24 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 4 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"临终三日老牛","color":"aqua","bold":true},{"text":" (pet garden slot x=24 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 4 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 4 as @e[tag=yssb_pet,tag=yssb_pet_3,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 4 as @e[tag=yssb_pet,tag=yssb_pet_3,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 4 as @e[tag=yssb_pet,tag=yssb_pet_3,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 5 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"宕机躺平柴犬","color":"aqua","bold":true},{"text":"（宠物园窝位 x=32 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 5 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"宕机躺平柴犬","color":"aqua","bold":true},{"text":" (pet garden slot x=32 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 5 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 5 as @e[tag=yssb_pet,tag=yssb_pet_4,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 5 as @e[tag=yssb_pet,tag=yssb_pet_4,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 5 as @e[tag=yssb_pet,tag=yssb_pet_4,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 6 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"冰岛鲸鱼节点","color":"aqua","bold":true},{"text":"（宠物园窝位 x=40 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 6 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"冰岛鲸鱼节点","color":"aqua","bold":true},{"text":" (pet garden slot x=40 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 6 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 6 as @e[tag=yssb_pet,tag=yssb_pet_5,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 6 as @e[tag=yssb_pet,tag=yssb_pet_5,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 6 as @e[tag=yssb_pet,tag=yssb_pet_5,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 10001 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"邻近熊猫","color":"aqua","bold":true},{"text":"（访客驿站槽位 x=-56 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 10001 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"邻近熊猫","color":"aqua","bold":true},{"text":" (visitor station slot x=-56 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 10001 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 10001 as @e[tag=yssb_visitor,tag=yssb_vis_0,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 10001 as @e[tag=yssb_visitor,tag=yssb_vis_0,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 10001 as @e[tag=yssb_visitor,tag=yssb_vis_0,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 10002 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"楼顶柴犬","color":"aqua","bold":true},{"text":"（访客驿站槽位 x=-50 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 10002 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"楼顶柴犬","color":"aqua","bold":true},{"text":" (visitor station slot x=-50 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 10002 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 10002 as @e[tag=yssb_visitor,tag=yssb_vis_1,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 10002 as @e[tag=yssb_visitor,tag=yssb_vis_1,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 10002 as @e[tag=yssb_visitor,tag=yssb_vis_1,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
execute if score @s yssb_bind matches 10003 unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宠台] ","color":"gold"},{"text":"账号已绑定 ","color":"#e2e8f0"},{"text":"摸鱼水獭","color":"aqua","bold":true},{"text":"（访客驿站槽位 x=-44 y=64 z=0），已高亮 15 秒。","color":"gray"}]
execute if score @s yssb_bind matches 10003 if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Find Pet] ","color":"gold"},{"text":"Bound account: ","color":"#e2e8f0"},{"text":"摸鱼水獭","color":"aqua","bold":true},{"text":" (visitor station slot x=-44 y=64 z=0), highlighted 15s.","color":"gray"}]
execute if score @s yssb_bind matches 10003 run scoreboard players set @s yssb_tmp 1
execute if score @s yssb_bind matches 10003 as @e[tag=yssb_visitor,tag=yssb_vis_2,limit=1] run effect give @s minecraft:glowing 15 0 true
execute if score @s yssb_bind matches 10003 as @e[tag=yssb_visitor,tag=yssb_vis_2,limit=1] at @s run particle minecraft:happy_villager ~ ~1 ~ 0.5 0.7 0.5 0.02 16 normal
execute if score @s yssb_bind matches 10003 as @e[tag=yssb_visitor,tag=yssb_vis_2,limit=1] at @s run particle minecraft:end_rod ~ ~1.6 ~ 0.3 0.6 0.3 0.02 6 normal
