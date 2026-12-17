# 由 mc_bridge 自动生成：按墓碑交互位置识别碑位并点亮碑旁长明烛
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_0,distance=..1.5] run setblock 66 64 0 minecraft:candle[lit=true]
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_0,distance=..1.5] run particle minecraft:flame 66.5 65.0 0.5 0.12 0.25 0.12 0.01 8 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_0,distance=..1.5] run particle minecraft:soul_fire_flame 66.5 65.0 0.5 0.1 0.2 0.1 0.01 4 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_0,distance=..1.5] run scoreboard players set @s yssb_tmp 1
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_1,distance=..1.5] run setblock 72 64 0 minecraft:candle[lit=true]
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_1,distance=..1.5] run particle minecraft:flame 72.5 65.0 0.5 0.12 0.25 0.12 0.01 8 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_1,distance=..1.5] run particle minecraft:soul_fire_flame 72.5 65.0 0.5 0.1 0.2 0.1 0.01 4 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_1,distance=..1.5] run scoreboard players set @s yssb_tmp 1
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_2,distance=..1.5] run setblock 78 64 0 minecraft:candle[lit=true]
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_2,distance=..1.5] run particle minecraft:flame 78.5 65.0 0.5 0.12 0.25 0.12 0.01 8 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_2,distance=..1.5] run particle minecraft:soul_fire_flame 78.5 65.0 0.5 0.1 0.2 0.1 0.01 4 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_2,distance=..1.5] run scoreboard players set @s yssb_tmp 1
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_3,distance=..1.5] run setblock 84 64 0 minecraft:candle[lit=true]
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_3,distance=..1.5] run particle minecraft:flame 84.5 65.0 0.5 0.12 0.25 0.12 0.01 8 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_3,distance=..1.5] run particle minecraft:soul_fire_flame 84.5 65.0 0.5 0.1 0.2 0.1 0.01 4 force
execute if entity @e[tag=yssb_tomb_interact,tag=yssb_tomb_3,distance=..1.5] run scoreboard players set @s yssb_tmp 1
