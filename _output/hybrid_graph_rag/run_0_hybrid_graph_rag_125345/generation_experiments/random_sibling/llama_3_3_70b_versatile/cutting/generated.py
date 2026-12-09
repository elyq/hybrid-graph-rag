# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: PlaceAction
# Valid: True

class CuttingAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be cut
        """
        arm: str
        """
        Arm that is currently holding the object
        """
        target_location: Pose
        """
        Pose in the world at which the object should be cut
        """
        tool: str
        """
        Tool that is currently being used for cutting
        """
        cutting_location: Pose
        """
        Pose in the world at which the cutting action should be performed
        """
        cutting_path: Path
        """
        Path that the cutting tool should follow
        """
        @with_tree
        def perform(self) -> None:
            CuttingMotion(
                object_desig=self.object_designator,
                arm=self.arm,
                target=self.target_location,
            ).resolve().perform()
        def to_sql(self) -> ORMCuttingAction:
            return ORMCuttingAction(self.tool)
        def insert(self, session, *args, **kwargs) -> ORMCuttingAction:
            action = super().insert(session)

            if self.tool:
                action.tool = self.tool
            else:
                action.tool = None

            if self.target_location:
                position = Position(*self.target_location.position_as_list())
                orientation = Quaternion(*self.target_location.orientation_as_list())
                session.add(position)
                session.add(orientation)
                session.commit()
                action.position = position.id
                action.orientation = orientation.id
            else:
                action.position = None
                action.orientation = None

            if self.cutting_path:
                path = self.cutting_path.insert(
                    session,
                )
                action.cutting_path = path.id
            else:
                action.cutting_path = None

            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        target_locations: List[Pose],
        arms: List[str],
        resolver=None,
    ):
        super(CuttingAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.target_locations: List[Pose] = target_locations
        self.arms: List[str] = arms

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return CuttingAction.Action(
            object_designator=obj_desig,
            arm=self.arms[0],
            target_location=self.target_locations[0],
            tool="",
            cutting_location=Pose(),
            cutting_path=Path(),
        )