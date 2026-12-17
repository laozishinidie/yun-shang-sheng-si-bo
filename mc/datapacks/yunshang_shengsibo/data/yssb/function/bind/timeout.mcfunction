scoreboard players set @s yssb_bind_mode 0
scoreboard players set @s yssb_bind_cd 0
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客账号绑定台] ","color":"gray"},{"text":"绑定模式已超时，可回到入口绑定台重新开始。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Bind] ","color":"gray"},{"text":"Bind mode timed out; return to the Bind desk to retry.","color":"#cbd5e1"}]
