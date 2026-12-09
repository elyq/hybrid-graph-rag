class detectAction(ActionDesignatorDescription):
    """Description of the action to detect items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        # Parameters as dataclass fields with type hints
        floor_area: Any

        @with_tree
        def perform(self) -> Any:
            # Call appropriate Motion classes to detect items on the floor
            DetectItemsMotion(floor_area=self.floor_area).resolve().perform()

        def to_sql(self) -> ORMdetectAction:
            return ORMdetectAction(
                floor_area=self.floor_area,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            orm_instance = self.to_sql()
            session.add(orm_instance)
            session.commit()
            return orm_instance

    def __init__(self, floor_area_description: Any, resolver=None):
        super(detectAction, self).__init__(resolver)
        self.floor_area_description = floor_area_description

    def ground(self) -> Action:
        return self.Action(self.floor_area_description.resolve())

    def __iter__(self):
        yield self.floor_area_description