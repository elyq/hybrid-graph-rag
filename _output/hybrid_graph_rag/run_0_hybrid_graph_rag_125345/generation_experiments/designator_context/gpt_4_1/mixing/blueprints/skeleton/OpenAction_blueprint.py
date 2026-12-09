# Node: OpenAction
# ID: OpenAction_blueprint
# Score: 1.0
# Source: sibling

class OpenAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be opened
        """
        arm: str
        """
        Arm that should be used for opening the container
        """

        @with_tree
        def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            OpeningMotion(self.object_designator, self.arm).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(
        self, object_designator_description: ObjectPart, arms: List[str], resolver=None
    ):
        super(OpenAction, self).__init__(resolver)
        self.object_designator_description: ObjectPart = object_designator_description
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.object_designator_description.resolve(), self.arms[0])