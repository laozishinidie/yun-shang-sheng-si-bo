scoreboard players set @s yssb_bind_mode 0
scoreboard players set @s yssb_bind_cd 0
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客账号绑定台] ","color":"gold"},{"text":"已取消绑定模式，原有绑定保持不变。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Bind] ","color":"gold"},{"text":"Bind mode cancelled; existing binding unchanged.","color":"#cbd5e1"}]
