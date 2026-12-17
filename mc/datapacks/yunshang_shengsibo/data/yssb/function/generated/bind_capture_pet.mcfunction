# 由 mc_bridge 自动生成：绑定模式下记录被右键的宠物槽位（0=无目标）
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_pet,tag=yssb_pet_0,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 1
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_pet,tag=yssb_pet_1,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 2
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_pet,tag=yssb_pet_2,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 3
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_pet,tag=yssb_pet_3,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 4
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_pet,tag=yssb_pet_4,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 5
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_pet,tag=yssb_pet_5,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 6
