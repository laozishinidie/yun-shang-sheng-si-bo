execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客合影] ","color":"light_purple"},{"text":"当前没有访客宠物在驿站，先引入访客再合影。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Photo] ","color":"light_purple"},{"text":"No visitor pet at the station; add a visitor first.","color":"#cbd5e1"}]
