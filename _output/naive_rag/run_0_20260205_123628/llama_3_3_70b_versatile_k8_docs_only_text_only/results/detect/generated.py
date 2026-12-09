class detectAction(ActionDesignatorDescription):
    """Description of the action to detect items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        floor_location: PoseStamped

        @with_tree
        def perform(self) -> Any:
            NavigateActionDescription(self.floor_location).resolve().perform()
            return DetectItemsAction().resolve().perform()

        def to_sql(self) -> ORMDetectAction:
            return ORMDetectAction(
                floor_location=self.floor_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(self.to_sql())

    def __init__(self, floor_location_description: PoseStamped, resolver=None):
        super(detectAction, self).__init__(resolver)
        self.floor_location_description = floor_location_description

    def ground(self) -> Action:
        return self.Action(self.floor_location_description.resolve())

    def __iter__(self):
        yield self.floor_location_description