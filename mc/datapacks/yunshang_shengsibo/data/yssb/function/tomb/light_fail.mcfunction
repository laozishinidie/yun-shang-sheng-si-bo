# 兜底：绑定的碑位表还没生成或附近没有可点亮的碑位
scoreboard players set @s yssb_tmp 1
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上墓园] ","color":"gray"},{"text":"这里暂时没有可点亮的长明烛。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Graveyard] ","color":"gray"},{"text":"No memorial candle to light here right now.","color":"#cbd5e1"}]
