using LocalTune.Core.Services;

namespace LocalTune.Tests;

public class PlayCounterTests
{
    [Fact]
    public void CountsOnce_WhenHalfPlayed()
    {
        var c = new PlayCounter();
        c.Start(200);
        int counts = 0;
        for (int i = 0; i < 190; i++) if (c.Advance(1)) counts++;
        Assert.Equal(1, counts);
        Assert.False(c.Finish(true)); // bereits gezählt
    }

    [Fact]
    public void NotCounted_BeforeHalf()
    {
        var c = new PlayCounter();
        c.Start(200);
        for (int i = 0; i < 99; i++) Assert.False(c.Advance(1));
        Assert.False(c.Counted);
    }

    [Fact]
    public void ExactlyHalf_Counts()
    {
        var c = new PlayCounter();
        c.Start(100);
        bool counted = false;
        for (int i = 0; i < 50; i++) counted |= c.Advance(1);
        Assert.True(counted);
    }

    [Fact]
    public void ManualSkip_After5Seconds_Counts()
    {
        var c = new PlayCounter();
        c.Start(300);
        c.Advance(5.5);
        Assert.True(c.Finish(natural: false));
    }

    [Fact]
    public void ManualSkip_Under5Seconds_DoesNotCount()
    {
        var c = new PlayCounter();
        c.Start(300);
        c.Advance(4.9);
        Assert.False(c.Finish(natural: false));
    }

    [Fact]
    public void ManualSkip_Exactly5Seconds_DoesNotCount()
    {
        var c = new PlayCounter();
        c.Start(300);
        c.Advance(5.0);
        Assert.False(c.Finish(natural: false));
    }

    [Fact]
    public void ManualSkip_AfterAlreadyCounted_DoesNotCountTwice()
    {
        var c = new PlayCounter();
        c.Start(100);
        for (int i = 0; i < 60; i++) c.Advance(1);
        Assert.True(c.Counted);
        Assert.False(c.Finish(natural: false));
    }

    [Fact]
    public void ShortTrack_NaturalEnd_Counts()
    {
        var c = new PlayCounter();
        c.Start(3); // kürzer als 5 s
        c.Advance(1.6);
        Assert.True(c.Counted || c.Finish(natural: true));
    }

    [Fact]
    public void Start_ResetsState()
    {
        var c = new PlayCounter();
        c.Start(100);
        for (int i = 0; i < 60; i++) c.Advance(1);
        c.Start(100);
        Assert.False(c.Counted);
        Assert.Equal(0, c.PlayedSeconds);
        Assert.True(c.IsActive);
    }

    [Fact]
    public void Finish_WithoutStart_DoesNothing()
    {
        var c = new PlayCounter();
        Assert.False(c.Finish(false));
    }

    [Fact]
    public void NegativeOrZeroDelta_IsIgnored()
    {
        var c = new PlayCounter();
        c.Start(100);
        Assert.False(c.Advance(0));
        Assert.False(c.Advance(-3));
        Assert.Equal(0, c.PlayedSeconds);
    }
}
