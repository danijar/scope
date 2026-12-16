import pathlib

import numpy as np
import pytest
import scope


class TestVideo:
    @pytest.mark.parametrize('channels', (3, 1))
    @pytest.mark.parametrize('fmt', (scope.formats.Video(fps=10),))
    def test_roundtrip(self, tmpdir, fmt, channels):
        logdir = pathlib.Path(tmpdir)
        writer = scope.Writer(logdir, workers=0, formats=[fmt])
        vid1 = np.ones((5, 64, 128, channels), np.uint8) + 12
        vid2 = np.ones((5, 64, 128, channels), np.uint8) + 255
        writer.add(0, {'foo': vid1})
        writer.add(5, {'foo': vid2})
        writer.flush()
        names = {x.name for x in (logdir / 'scope').glob('*')}
        assert len(names) == 1
        name = list(names)[0]
        assert name in ('foo.mp4', 'foo.webm')
        assert (logdir / 'scope' / name / 'index').stat().st_size == (
            8 + 8
        ) * 2
        assert len(list((logdir / 'scope' / name).glob('*'))) == 1 + 2
        reader = scope.Reader(logdir)
        assert reader.keys() == ('foo',)
        assert reader.length('foo') == 2
        steps, filenames = reader['foo']
        assert (steps == np.array([0, 5])).all()
        values = [reader.load('foo', x) for x in filenames]
        assert all(x.dtype == np.uint8 for x in values)
        assert np.allclose(values, [vid1, vid2], rtol=0.1, atol=3)

    @pytest.mark.parametrize('channels', (3, 1))
    def test_stream(self, tmpdir, channels):
        logdir = pathlib.Path(tmpdir)
        writer = scope.Writer(logdir, workers=0)
        vid1 = np.ones((5, 64, 128, channels), np.uint8) + 12
        vid2 = np.ones((7, 64, 128, channels), np.uint8) + 200
        stream = scope.formats.VideoStream(fps=10)
        for frame in vid2:
            stream.add(frame)
        writer.add(0, {'foo': vid1})
        writer.add(5, {'foo': stream})
        writer.flush()
        reader = scope.Reader(logdir)
        steps, filenames = reader['foo']
        assert (steps == np.array([0, 5])).all()
        values = [reader.load('foo', x) for x in filenames]
        assert values[1].shape == (7, 64, 128, 3)
        for value, video in zip(values, [vid1, vid2]):
            assert np.allclose(value, video, rtol=0.1, atol=3)

    def test_stream_closed(self):
        stream = scope.formats.VideoStream(fps=10)
        stream.add(np.zeros((64, 128, 3), np.uint8))
        result = stream.close()
        assert stream.close() is result
        with pytest.raises(AssertionError):
            stream.add(np.zeros((64, 128, 3), np.uint8))

    def test_stream_ext(self):
        stream = scope.formats.VideoStream(fps=10, ext='mp4')
        assert scope.formats.Video(ext='mp4').valid(stream)
        assert not scope.formats.Video(ext='webm').valid(stream)
