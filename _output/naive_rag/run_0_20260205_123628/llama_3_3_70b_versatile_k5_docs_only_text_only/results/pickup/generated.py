class pickupAction(ActionDesignatorDescription):
    """Description of the action to pick up an object."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            MoveAndPickUp(self.object_designator, arms=[Arms.LEFT, Arms.RIGHT],
                          grasps=[ApproachDirection.FRONT.value, ApproachDirection.LEFT.value, ApproachDirection.RIGHT.value, VerticalAlignment.TOP.value]).resolve().perform()

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_name=self.object_designator.resolve().name,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            pickup_action = ORMpickupAction(
                object_name=self.object_designator.resolve().name,
            )
            session.add(pickup_action)
            session.commit()
            return pickup_action


    def __init__(self, object_description: ObjectDesignatorDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description)

    def __iter__(self):
        yield self.object_description