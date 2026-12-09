class detectAction(ActionDesignatorDescription):
    """Description of the action to detect items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        floor_location: PoseStamped

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes like: SomeMotion(...).resolve().perform()
            NavigateActionDescription(target_location=self.floor_location).resolve().perform()
            return DetectItemsActionDescription().resolve().perform()

        def to_sql(self) -> ORMdetectAction:
            # TODO
            return ORMdetectAction(
                floor_location=self.floor_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: insert into DB through ORMClass
            session.add(self.to_sql())
            session.commit()

    def __init__(self, floor_location_description: PoseStamped, resolver=None):
        super(detectAction, self).__init__(resolver)
        self.floor_location_description = floor_location_description

    def ground(self) -> Action:
        return self.Action(self.floor_location_description.resolve())

    def __iter__(self):
        yield self.floor_location_description