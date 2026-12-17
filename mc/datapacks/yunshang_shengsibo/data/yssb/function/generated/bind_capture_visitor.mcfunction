# 由 mc_bridge 自动生成：绑定模式下记录被右键的访客槽位（0=无目标）
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_visitor,tag=yssb_vis_0,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 10001
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_visitor,tag=yssb_vis_1,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 10002
execute if score @s yssb_bind_try matches 0 if entity @e[tag=yssb_visitor,tag=yssb_vis_2,limit=1,sort=nearest,distance=..4] run scoreboard players set @s yssb_bind_try 10003
