# 手持蜡烛/火把等右键墓碑：按当前执行位置查表找碑位并点亮长明烛
scoreboard players set @s yssb_tmp 0
function yssb:generated/tomb_light_dispatch
execute if score @s yssb_tmp matches 1 run function yssb:tomb/light_ok
execute if score @s yssb_tmp matches 0 run function yssb:tomb/light_fail
