# Ground Truth: CuttingAction
# Source: inputs/action_designators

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

        arm: str
        """
        The arm that should be used for cutting.
        """

        grasp: str
        """
        The grasp that should be used for cutting. For example, 'left' or 'right'.
        """

        slice_thickness: float
        """
        The upper bound thickness of the slices.
        """

        tool: str
        """
        The tool to cut with.
        """

        technique: str
        """
        Technique used to cut the object.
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
            Perform the cutting action using the specified object, arm, grasp, slice thickness, tool, and technique.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()

            # Get grasp orientation and target pose
            grasp = robot_description.grasps.get_orientation_for_grasp(self.grasp)
            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object
            obj_dim = object.get_object_dimensions()

            dim = [max(obj_dim[0], obj_dim[1]), min(obj_dim[0], obj_dim[1]), obj_dim[2]]
            oTm = object.get_pose()
            object_pose = object.local_transformer.transform_to_object_frame(
                oTm, object
            )

            # from bread_dim calculate def a calculation that gets me the highest number from the first 2 entries
            # Given slice thickness is 3 cm or 0.03 meters
            slice_thickness = self.slice_thickness
            # Calculate slices and transform them to the map frame with orientation
            obj_length = dim[0]
            obj_width = dim[1]
            obj_height = dim[2]

            # Calculate the starting Y-coordinate offset (half the width minus half a slice thickness)
            if self.technique == "halving":
                start_offset = 0
                num_slices = 1
            else:
                num_slices = 1
                # int(obj_length // slice_thickness))
                start_offset = 0
                # -obj_length / 2 + slice_thickness / 2)

            # Calculate slice coordinates
            slice_coordinates = [
                start_offset + i * slice_thickness for i in range(num_slices)
            ]

            # Transform slice coordinates to map frame with orientation
            slice_poses = []
            for x in slice_coordinates:
                tmp_pose = object_pose.copy()
                tmp_pose.pose.position.y -= 3 * obj_width
                tmp_pose.pose.position.x = x
                sTm = object.local_transformer.transform_pose(tmp_pose, "map")
                slice_poses.append(sTm)

            for slice_pose in slice_poses:
                # rotate the slice_pose by grasp
                ori = multiply_quaternions(
                    [
                        slice_pose.orientation.x,
                        slice_pose.orientation.y,
                        slice_pose.orientation.z,
                        slice_pose.orientation.w,
                    ],
                    grasp,
                )

                oriR = axis_angle_to_quaternion([0, 0, 1], 90)
                oriM = multiply_quaternions(
                    [oriR[0], oriR[1], oriR[2], oriR[3]],
                    [ori[0], ori[1], ori[2], ori[3]],
                )

                adjusted_slice_pose = slice_pose.copy()

                # Set the orientation of the object pose by grasp in MAP
                adjusted_slice_pose.orientation.x = oriM[0]
                adjusted_slice_pose.orientation.y = oriM[1]
                adjusted_slice_pose.orientation.z = oriM[2]
                adjusted_slice_pose.orientation.w = oriM[3]

                # Adjust the position of the object pose by grasp in MAP
                lift_pose = adjusted_slice_pose.copy()
                lift_pose.pose.position.z += 2 * obj_height
                # Perform the motion for lifting the tool
                BulletWorld.current_bullet_world.add_vis_axis(lift_pose)
                MoveTCPMotion(lift_pose, self.arm).resolve().perform()
                # Perform the motion for cutting the object
                BulletWorld.current_bullet_world.add_vis_axis(adjusted_slice_pose)
                MoveTCPMotion(adjusted_slice_pose, self.arm).resolve().perform()
                # Perform the motion for lifting the tool
                BulletWorld.current_bullet_world.add_vis_axis(lift_pose)
                MoveTCPMotion(lift_pose, self.arm).resolve().perform()

        def to_sql(self) -> ORMCuttingAction:
            """
            Convert the action to a corresponding SQL representation for storage.
            """
            return ORMCuttingAction(self.arm, self.grasp)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            """
            Insert the cutting action into the database session.
            """
            action = super().insert(session)
            # Additional logic for inserting cutting action data goes here
            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        """
        Initialize the CuttingAction with object designators, arms, and grasps.

        :param object_designator_description: Object designator for the object to be cut.
        :param arms: List of possible arms that could be used.
        :param grasps: List of possible grasps for the cutting action.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def __iter__(self):
        for object_, grasp, arm in itertools.product(
            iter(self.object_designator_description), self.grasps, self.arms
        ):
            yield self.Action(
                object_,
                arm,
                grasp,
                slice_thickness=0.05,
                tool="big_knife",
                technique="slicing",
            )

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        return next(iter(self))
