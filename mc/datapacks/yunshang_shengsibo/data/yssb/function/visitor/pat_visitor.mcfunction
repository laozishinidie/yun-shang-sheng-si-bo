# 空手抚摸访客宠物
scoreboard players set @s yssb_tmp 1
function yssb:generated/species_pat_sound
particle minecraft:heart ~ ~1.7 ~ 0.4 0.35 0.4 0.02 5 force
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[访客驿站] ","color":"aqua"},{"text":"你轻轻摸了摸来访宠物 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_visitor,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 的头（名片仅含公开信息，零 IP/域名/配置/商家名）。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Visitor Station] ","color":"aqua"},{"text":"You gently petted visitor pet ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_visitor,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" (public fields only, zero IP/domain/config/vendor).","color":"#cbd5e1"}]
