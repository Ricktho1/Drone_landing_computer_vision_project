% This is an illustrative script to solve the IK problem for the example
% project writeup.

% Okay, it's in Matlab.

% Set up basic parameters of the problem
l = 5;
r = 5;

theta = (0:0.5:359.9) * pi / 180;

% Generate target positions
t = r * [cos(theta);sin(theta)];

% Do the IK
theta_IK = atan2(t(2, :), t(1, :));

% Work out the positions
e = l * [cos(theta_IK);sin(theta_IK)];

% Work out the errors
s = norm(t-e);

% Filename prefix
prefix=sprintf('l%dr%d_', l, r)

% Plot the target and effector positions
figure(1)
hold off
plot(t(1,:), t(2, :), '.', 'LineWidth', 2)
hold on
plot(e(1,:), e(2, :), 'LineWidth', 2)
axis equal
axis square
title('Target and end effector positions')
legend('Target', 'End effector')
print('-depsc', strcat(prefix, 'positions.eps'));

% Plot the angles
figure(2)
hold off
plot(theta, 'LineWidth', 2)
hold on
plot(theta_IK, 'LineWidth', 2)
axis equal
axis square
title('True and estimated joint angle')
legend('True', 'Estimated')
print('-depsc', strcat(prefix, 'angles.eps'));

% Plot the errors
figure(3)
hold off
s=sum((t-e).^2);
plot(s, 'LineWidth', 2)
axis equal
axis square
title('Euclidean error')
print('-depsc', strcat(prefix, 'errors.eps'));