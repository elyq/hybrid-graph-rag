class MixingAction(ActionDesignatorDescription):
    """
    Designator to let the robot perform a mixing action.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the Mixing action.
        """

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be mixed.
        """

        arm: str
        """
        The arm that should be used for mixing.
        """

        tool: str
        """
        The tool to mix with.
        """

        technique: str
        """
        Technique used to mix the object.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False, repr=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the mixing action using the specified object, arm, tool, and technique.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()

            # Get grasp orientation and target pose
            grasp = robot_description.grasps.get_orientation_for_grasp("front")
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            obj_dim = object.get_object_dimensions()

            dim = [max(obj_dim[0], obj_dim[1]), min(obj_dim[0], obj_dim[1]), obj_dim[2]]
            oTm = object.get_pose()
            object_pose = object.local_transformer.transform_to_object_frame(
                oTm, object
            )

            # Calculate mix coordinates
            mix_coordinates = [
                object_pose.pose.position.x,
                object_pose.pose.position.y,
                object_pose.pose.position.z,
            ]

            # Transform mix coordinates to the map frame with orientation
            mix_poses = []
            for _ in range(3):
                tmp_pose = object_pose.copy()
                tmp_pose.pose.position.x += 0.05
                mix_poses.append(tmp_pose)
                tmp_pose = object_pose.copy()
                tmp_pose.pose.position.x -= 0.05
                mix_poses.append(tmp_pose)

            for mix_pose in mix_poses:
                # rotate the mix_pose by grasp
                ori = multiply_quaternions(
                    [
                        mix_pose.orientation.x,
                        mix_pose.orientation.y,
                        mix_pose.orientation.z,
                        mix_pose.orientation.w,
                    ],
                    grasp,
                )

                oriR = axis_angle_to_quaternion([0, 0, 1], 90)
                oriM = multiply_quaternions(
                    [oriR[0], oriR[1], oriR[2], oriR[3]],
                    [ori[0], ori[1], ori[2], ori[3]],
                )

                adjusted_mix_pose = mix_pose.copy()

                # Set the orientation of the object pose by grasp in MAP
                adjusted_mix_pose.orientation.x = oriM[0]
                adjusted_mix_pose.orientation.y = oriM[1]
                adjusted_mix_pose.orientation.z = oriM[2]
                adjusted_mix_pose.orientation.w = oriM[3]

                # Adjust the position of the object pose by grasp in MAP
                lift_pose = adjusted_mix_pose.copy()
                lift_pose.pose.position.z += 2 * obj_dim[2]
                # Perform the motion for lifting the tool
                BulletWorld.current_bullet_world.add_vis_axis(lift_pose)
                MoveTCPMotion(lift_pose, self.arm).resolve().perform()
                # Perform the motion for mixing the object
                BulletWorld.current_bullet_world.add_vis_axis(adjusted_mix_pose)
                MoveTCPMotion(adjusted_mix_pose, self.arm).resolve().perform()
                # Perform the motion for lifting the tool
                BulletWorld.current_bullet_world.add_vis_axis(lift_pose)
                MoveTCPMotion(lift_pose, self.arm).resolve().perform()

        def to_sql(self) -> ORMMixingAction:
            """
            Convert the action to a corresponding SQL representation for storage.
            """
            return ORMMixingAction(self.arm, self.tool)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            """
            Insert the mixing action into the database session.
            """
            action = super().insert(session)
            # Additional logic for inserting mixing action data goes here
            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        tools: List[str],
        resolver=None,
    ):
        """
        Initialize the MixingAction with object designators, arms, and tools.

        :param object_designator_description: Object designator for the object to be mixed.
        :param arms: List of possible arms that could be used.
        :param tools: List of possible tools for the mixing action.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms
        self.tools: List[str] = tools

    def __iter__(self):
        for object_, arm, tool in itertools.product(
            iter(self.object_designator_description), self.arms, self.tools
        ):
            yield self.Action(
                object_,
                arm,
                tool,
                technique="mixing",
            )

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        return next(iter(self))