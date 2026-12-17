# 切换当前玩家语言（0/缺省=中文，1=English），先快照旧值再翻转，按切换后语言提示
advancement revoke @s only yssb:interact/lang
scoreboard players operation @s yssb_tmp = @s yssb_lang
execute if score @s yssb_tmp matches 1 run scoreboard players set @s yssb_lang 0
execute unless score @s yssb_tmp matches 1 run scoreboard players set @s yssb_lang 1
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[语言 Language] ","color":"aqua"},{"text":"已切换为中文。","color":"green"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Language 语言] ","color":"aqua"},{"text":"Switched to English.","color":"green"}]
