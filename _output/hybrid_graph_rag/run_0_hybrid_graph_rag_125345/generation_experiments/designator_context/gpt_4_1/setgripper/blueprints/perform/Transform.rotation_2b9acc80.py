# Node: Transform.rotation
# ID: Transform.rotation_2b9acc80
# Score: 0.7286266691599446
# Source: framework

    @rotation.setter
    def rotation(self, value):
        if not type(value) == list and not type(value) == GeoQuaternion:
            rospy.logwarn(
                "Value of the rotation can only be a list or a geometry.msgs/Quaternion"
            )
            return
        if type(value) == list and len(value) == 4:
            rotation = np.array(value)

        else:
            rotation = np.array([value.x, value.y, value.z, value.w])
        # This is used instead of np.linalg.norm since numpy is too slow on small arrays
        mag = math.sqrt(sum(v**2 for v in rotation))
        normed_rotation = rotation / mag

        self.transform.rotation.x = normed_rotation[0]
        self.transform.rotation.y = normed_rotation[1]
        self.transform.rotation.z = normed_rotation[2]
        self.transform.rotation.w = normed_rotation[3]