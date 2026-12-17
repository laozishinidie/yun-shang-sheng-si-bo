# 绑定模式下右键访客宠物：先把槽位号记入临时分数，成功后再覆盖正式绑定
scoreboard players set @s yssb_tmp 1
scoreboard players set @s yssb_bind_try 0
function yssb:generated/bind_capture_visitor
execute if score @s yssb_bind_try matches 1.. run function yssb:bind/bound_ok
execute unless score @s yssb_bind_try matches 1.. run function yssb:bind/bound_fail
