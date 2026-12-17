# 当前没有任何宠物/访客可藏宝
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[寻宝台] ","color":"gold"},{"text":"当前没有可藏宝的宠物或访客，先引入它们再开始寻宝。","color":"#cbd5e1"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Treasure Hunt] ","color":"gold"},{"text":"No pet or visitor to hide as treasure yet.","color":"#cbd5e1"}]
