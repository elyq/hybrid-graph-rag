# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: PlaceAction
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be placed
        """
        arms: list[str]
        """
        List of arms to be parked
        """
        park_positions: list[Pose]
        """
        List of poses where each arm should be parked
        """
        park_orientation: Optional[Orientation] = None
        """
        Optional orientation to be used when parking the arms
        """

        @with_tree
        def perform(self) -> None:
            ParkArmsMotion(
                arms=self.arms,
                park_position=self.park_positions,
            ).resolve().perform()

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arms)

        def insert(self, session, *args, **kwargs) -> ORMParkArmsAction:
            action = super().insert(session)

            if hasattr(self, "left_arm_pose") and self.left_arm_pose:
                left_pose = self.left_arm_pose.insert(session)
                action.left_arm_pose = left_pose.id
            else:
                action.left_arm_pose = None

            if hasattr(self, "right_arm_pose") and self.right_arm_pose:
                right_pose = self.right_arm_pose.insert(session)
                action.right_arm_pose = right_pose.id
            else:
                action.right_arm_pose = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(ParkArmsAction, self).__init__(resolver)
        self.object_designator_description = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        object_desig = (
            self.object_designator_description
            if isinstance(self.object_designator_description, ObjectDesignatorDescription.Object)
            else self.object_designator_description.resolve()
        )
        return self.Action(
            object_designator=object_desig,
            arms=self.arms,
            park_positions=self.target_locations,
        )