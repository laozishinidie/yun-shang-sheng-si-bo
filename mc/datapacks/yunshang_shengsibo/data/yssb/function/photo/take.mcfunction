# 合影点：当前访客先回槽位并面向镜头；3 秒后闪光
advancement revoke @s only yssb:interact/photo
execute if entity @e[tag=yssb_visitor] run function yssb:generated/photo_pose
execute if entity @e[tag=yssb_visitor] run function yssb:photo/ready
execute unless entity @e[tag=yssb_visitor] run function yssb:photo/empty
