"""Research operator API boundary."""
from fastapi import HTTPException
from .research import ResearchConflict


def checked(call, *args):
    try:
        return call(*args)
    except ResearchConflict as error:
        raise HTTPException(409, str(error)) from None
    except (ValueError, TypeError) as error:
        raise HTTPException(422, str(error)) from None
    except KeyError as error:
        raise HTTPException(404, str(error)) from None
