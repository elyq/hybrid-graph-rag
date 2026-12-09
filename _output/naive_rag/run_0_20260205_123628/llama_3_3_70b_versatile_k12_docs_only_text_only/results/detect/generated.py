class detectAction(ActionDesignatorDescription):
    """Description of the action to detect items on the floor."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        floor_location: PoseStamped

        @with_tree
        def perform(self) -> Any:
            DetectFloorItemsMotion(self.floor_location).resolve().perform()
            pass

        def to_sql(self) -> ORMdetectAction:
            return ORMdetectAction(
                floor_location=self.floor_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            session.add(self.to_sql())
            session.commit()


    def __init__(self, floor_location: PoseStamped, resolver=None):
        super(detectAction, self).__init__(resolver)
        self.floor_location = floor_location

    def ground(self) -> Action:
        return self.Action(self.floor_location)

    def __iter__(self):
         yield self.floor_location