# Generated skeleton for PlaceAction
# Method: Blueprint-based (no LLM)
# Derived from: PickUpAction (ref_idx=0)
# Structure preserved, implementations stripped to '...'

class PlaceAction(ActionDesignatorDescription):

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be picked up
        """

        arm: str
        """
        The arm that should be used for pick up
        """

        grasp: str
        """
        The grasp that should be used. For example, 'left' or 'right'
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

    @with_tree
    def perform(self) -> None:
        ...
    def to_sql(self) -> ORMPickUpAction:
    def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
    def __init__(
        ...
    def ground(self) -> Action: