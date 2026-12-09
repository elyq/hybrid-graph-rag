#! pylint: skip-file
# type: ignore

class CuttingAction(ActionDesignatorDescription):
    """
    Designator to let the robot perform a cutting action.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the Cutting action.
        """

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut.
        """

        object_tool_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the cutting tool.
        """

        arm: str
        """
        The arm that should be used for cutting.
        """

        grasp: str
        """
        The grasp that should be used for cutting. For example, 'left' or 'right'.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the cutting action using the specified object, tool, arm, and grasp.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()
            object = self.object_designator.bullet_world_object

            obj_dim = object.get_object_dimensions()
            dim = [max(obj_dim[0], obj_dim[1]), min(obj_dim[0], obj_dim[1]), obj_dim[2]]
            obj_height = dim[2]
            oTm = object.get_pose()
            object_pose = object.local_transformer.transform_to_object_frame(
                oTm, object
            )

            # Define a simple linear cutting trajectory across the object
            def generate_cutting_poses(pose, length, steps):
                x_start, y_start, z_start = (
                    pose.pose.position.x,
                    pose.pose.position.y,
                    pose.pose.position.z,
                )
                cutting_poses = []
                for t in range(steps):
                    tmp_pose = pose.copy()
                    x = x_start - length / 2 + (length * t) / (steps - 1)
                    y = y_start
                    z = z_start + obj_height + 0.02  # slightly above the object
                    tmp_pose.pose.position.x = x
                    tmp_pose.pose.position.y = y
                    tmp_pose.pose.position.z = z
                    cuttingTm = object.local_transformer.transform_pose(tmp_pose, "map")
                    cutting_poses.append(cuttingTm)
                    BulletWorld.current_bullet_world.add_vis_axis(cuttingTm)
                return cutting_poses

            # Cutting trajectory: straight line along the longest axis
            cut_length = dim[0] * 0.8  # 80% of the object length
            cutting_poses = generate_cutting_poses(object_pose, cut_length, 10)

            BulletWorld.current_bullet_world.remove_vis_axis()
            for cutting_pose in cutting_poses:
                oriR = axis_angle_to_quaternion([1, 0, 0], 180)
                ori = multiply_quaternions(
                    [
                        cutting_pose.orientation.x,
                        cutting_pose.orientation.y,
                        cutting_pose.orientation.z,
                        cutting_pose.orientation.w,
                    ],
                    oriR,
                )
                adjusted_cut_pose = cutting_pose.copy()
                adjusted_cut_pose.orientation.x = ori[0]
                adjusted_cut_pose.orientation.y = ori[1]
                adjusted_cut_pose.orientation.z = ori[2]
                adjusted_cut_pose.orientation.w = ori[3]

                MoveTCPMotion(adjusted_cut_pose, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        object_tool_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        """
        Initialize the CuttingAction with object and tool designators, arms, and grasps.

        :param object_designator_description: Object designator for the object to be cut.
        :param object_tool_designator_description: Object designator for the cutting tool.
        :param arms: List of possible arms that could be used.
        :param grasps: List of possible grasps for the cutting action.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.object_tool_designator_description: ObjectDesignatorDescription = (
            object_tool_designator_description
        )
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        return self.Action(
            self.object_designator_description.ground(),
            self.object_tool_designator_description.ground(),
            self.arms[0],
            self.grasps[0],
        )