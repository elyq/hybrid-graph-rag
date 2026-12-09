class pickupAction(ActionDesignatorDescription):
    """Description of the pickup action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            MoveAndPickUp(self.object_designator, arms=[Arms.LEFT, Arms.RIGHT], 
                          grasps=[ApproachDirection.FRONT, ApproachDirection.LEFT, ApproachDirection.RIGHT, VerticalAlignment.TOP]).resolve().perform()
            pass

        def to_sql(self) -> ORMpickupAction:
            return ORMpickupAction(
                object_designator=self.object_designator,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            pickup_action = self.to_sql()
            session.add(pickup_action)
            session.commit()
            return pickup_action



    def __init__(self, object_description: ObjectDesignatorDescription, resolver=None):
        super(pickupAction, self).__init__(resolver)
        self.object_description = object_description

    def ground(self) -> Action:
        return self.Action(self.object_description.resolve())

    def __iter__(self):
         yield self.object_description