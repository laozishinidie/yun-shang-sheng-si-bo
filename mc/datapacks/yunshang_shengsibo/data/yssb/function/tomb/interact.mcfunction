# 玩家右键账号墓碑/告示牌交互命中框
advancement revoke @s only yssb:interact/tomb
execute as @s at @s at @e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..6] run function yssb:tomb/handle_click
