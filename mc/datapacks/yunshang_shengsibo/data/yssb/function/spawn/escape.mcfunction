# 回入口兜底：把玩家送回入口安全点并提示
advancement revoke @s only yssb:interact/escape
function yssb:generated/spawn_entry
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[入口] ","color":"green"},{"text":"已回到园区入口安全点。","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Spawn] ","color":"green"},{"text":"Returned to the park entrance.","color":"#e2e8f0"}]
