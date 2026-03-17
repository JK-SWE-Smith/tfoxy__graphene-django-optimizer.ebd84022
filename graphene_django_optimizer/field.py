import types
from graphene.types.field import Field
from graphene.types.unmountedtype import UnmountedType

from .hints import OptimizationHints


def field(field_type, *args, **kwargs):
    if isinstance(field_type, UnmountedType):
        field_type = Field.mounted(field_type)

    optimization_hints = OptimizationHints(*args, **kwargs)
    wrap_resolve = field_type.wrap_resolve

    def get_optimized_resolver(self, parent_resolver):
        hints = optimization_hints
    
        def resolve(source, info, **kwargs):
            # Apply optimization hints if available
            if hints:
                # Check if hints specify a dataloader to use for batching
                loader_name = getattr(hints, 'loader_name', None)
                if loader_name:
                    loader = info.context.get(loader_name)
                    if loader:
                        # Get the key from the source object to load by
                        key_field = getattr(hints, 'key_field', 'id')
                        key = getattr(source, key_field, None)
                        if key is not None:
                            return loader.load(key)
        
            # Fall back to the parent resolver
            return parent_resolver(source, info, **kwargs)
    
        return resolve

    field_type.wrap_resolve = types.MethodType(get_optimized_resolver, field_type)
    return field_type
