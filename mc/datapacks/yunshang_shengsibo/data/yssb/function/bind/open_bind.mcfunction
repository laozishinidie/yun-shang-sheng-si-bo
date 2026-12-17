# 绑定台：再次右键可取消当前绑定模式
execute if score @s yssb_bind_mode matches 1 run function yssb:bind/cancel
execute unless score @s yssb_bind_mode matches 1 run function yssb:bind/start
