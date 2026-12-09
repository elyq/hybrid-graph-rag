# pylint: skip-file
# type: ignore

# Generated: CuttingAction
# Exemplar: All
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
        The arm that should be used for cutting
        """
        tool: str
        """
        The tool that should be used for cutting
        """
        target_location: Pose
        """
        Pose in the world where the cut should be performed
        """
        object_at_execution: Optional[ObjectDesignatorDescription.Object] = None
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            MoveTCPMotion(
                self.target_location, self.arm
            ).resolve().perform()
            CuttingMotion(self.object_designator, self.arm, self.tool).resolve().perform()

        def to_sql(self) -> ORMCuttingAction:
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            if self.object_designator:
                od = self.object_designator.insert(
                    session,
                )
                action.object = od.id
            else:
                action.object = None

            session.add(action)
            session.commit()

            return action

    def __init__(
        self,
        object_designator_description: Union[ObjectDesignatorDescription, ObjectDesignatorDescription.Object],
        arms: List[str],
        tools: List[str],
        target_locations: List[Pose],
        resolver=None,
    ):
        super().__init__(resolver)
        self.object_designator_description = object_designator_description
        self.arms = arms
        self.tools = tools
        self.target_locations = target_locations

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )

        return self.Action(
            obj_desig,
            self.arms[0],
            self.tools[0],
            self.target_locations[0]
        )