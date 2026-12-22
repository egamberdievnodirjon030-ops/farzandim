"""Sahna ro'yxati (run.py va sc_*.py o'rtasida)"""
SC = {}


def scene(_id, **meta):
    def w(fn):
        assert _id not in SC, _id
        SC[_id] = (fn, meta)
        return fn

    return w
