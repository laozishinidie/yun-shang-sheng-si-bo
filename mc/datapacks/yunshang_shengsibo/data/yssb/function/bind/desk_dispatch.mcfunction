# 以最近服务台命中区分：1=账号绑定台，2=寻宠台
scoreboard players set @s yssb_tmp 0
execute if entity @e[tag=yssb_bind_desk,distance=..1.5] run scoreboard players set @s yssb_tmp 1
execute if entity @e[tag=yssb_find_desk,distance=..1.5] run scoreboard players set @s yssb_tmp 2
execute if score @s yssb_tmp matches 1 run function yssb:bind/open_bind
execute if score @s yssb_tmp matches 2 run function yssb:bind/open_find
