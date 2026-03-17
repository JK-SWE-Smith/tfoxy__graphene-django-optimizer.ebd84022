import graphql
from graphql import GraphQLSchema, GraphQLObjectType, FieldNode
from graphql.execution.execute import get_field_def

noop = lambda *args, **kwargs: None


def is_iterable(obj):
    """TODO: Implement this function"""
    try:
        iter(obj)
        return True
    except TypeError:
        return False


def get_field_def_compat(
    schema: GraphQLSchema, parent_type: GraphQLObjectType, field_node: FieldNode
):
    return get_field_def(
        schema,
        parent_type,
        field_node.name.value if graphql.version_info >= (3, 2) else field_node,
    )
