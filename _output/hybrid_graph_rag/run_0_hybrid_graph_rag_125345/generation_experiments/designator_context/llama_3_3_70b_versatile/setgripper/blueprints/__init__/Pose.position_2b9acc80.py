# Node: Pose.position
# ID: Pose.position_2b9acc80
# Score: 0.7500053298080245
# Source: framework

    @position.setter
    def position(self, value) -> None:
        if (
            not type(value) == list
            and not type(value) == tuple
            and not type(value) == GeoPose
        ):
            print(type(value))
            rospy.logwarn("Position can only be a list or geometry_msgs/Pose")
            return
        if type(value) == list or type(value) == tuple and len(value) == 3:
            self.pose.position.x = value[0]
            self.pose.position.y = value[1]
            self.pose.position.z = value[2]
        else:
            self.pose.position = value