# 绑定失败：旧绑定不变，退出绑定模式
scoreboard players set @s yssb_bind_mode 0
scoreboard players set @s yssb_bind_cd 0
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客账号绑定台] ","color":"gray"},{"text":"附近没有可绑定的宠物，旧绑定保持不变。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Bind] ","color":"gray"},{"text":"No bindable pet nearby; existing binding unchanged.","color":"#cbd5e1"}]
